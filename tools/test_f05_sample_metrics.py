import tempfile
import unittest
from pathlib import Path
from f05_sample_metrics import read_callback_samples, rolling_cpu, clip_resources
from f05_sample_metrics import profiler_window, check_rgb_coverage
from f05_sample_metrics import observed_black_frames
from verify_f05_performance import evaluate
import json


class CallbackEvidenceTests(unittest.TestCase):
    def parse(self, lines):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'stats.csv'
            path.write_text('schema,2\n'+lines,encoding='utf-8')
            return read_callback_samples(path)

    def test_delayed_writer_retains_each_frame_and_exact_filter_identity(self):
        frames,_,errors=self.parse('sample,1,1,100000000,100,0,0\n'
            'sample,2,2,100000000,101,0.9,0\n'
            'sample,1,3,116666667,117,0,0\n'
            'sample,2,4,116666667,118,0.1,0\n'
            'sample,1,5,133333334,134,0,0\nintegrity,5,5,0\n')
        self.assertEqual(errors,[])
        self.assertEqual([f['filter'] for f in frames],[0.1,0])
        self.assertTrue(all(f['delta']<25 for f in frames))

    def test_real_timestamp_jump_survives_complete_sequence(self):
        frames,_,errors=self.parse('sample,1,1,100000000,100,0,0\n'
            'sample,1,2,133333334,134,0,0\nintegrity,2,2,0\n')
        self.assertEqual(errors,[])
        self.assertGreater(frames[0]['delta'],25)

    def test_gap_overflow_and_missing_footer_fail_closed(self):
        for tail in ('','integrity,3,2,1\n','integrity,2,2,0\n'):
            _,_,errors=self.parse('sample,1,1,100000000,100,0,0\n'
                'sample,1,3,133333334,134,0,0\n'+tail)
            self.assertTrue(errors)

    def test_nonfinite_or_duplicate_timestamp_rejected(self):
        for ns,wall in (('100000000','101'),('116666667','nan')):
            _,_,errors=self.parse('sample,1,1,100000000,100,0,0\n'
                f'sample,1,2,{ns},{wall},0,0\nintegrity,2,2,0\n')
            self.assertTrue(errors)

    def test_cpu_windows_overlap_and_clip(self):
        rows=[dict(t=i*1000,interval=1000,cpu=10 if i<=10 else 100) for i in range(1,13)]
        self.assertEqual(rolling_cpu(rows),[10,19,28])
        clipped=clip_resources(rows,500,11500)
        self.assertEqual(sum(r['interval'] for r in clipped),11000)
        self.assertEqual(rolling_cpu(clipped),[19,23.5])

    def test_verifier_keeps_integrity_failure_even_with_zero_observed_drops(self):
        with tempfile.TemporaryDirectory() as directory:
            d=Path(directory)
            (d/'meta.json').write_text(json.dumps(dict(warmup_s=0,measure_s=2)),encoding='utf-8')
            lines=['schema,2','ready,0']
            for i in range(1,121):
                lines.append(f'sample,1,{i},{i*16666667},{i*16.666667},0,0')
            # Good frames alone cannot compensate for a lost final accounting record.
            (d/'stats.csv').write_text('\n'.join(lines)+'\n',encoding='utf-8')
            problems,pending,values,rate=evaluate(d,'30','A',d)
            self.assertEqual(rate,0)
            self.assertTrue(any('integrity' in p for p in pending))
            self.assertTrue(any('diagnostic duration' in p for p in pending))

    def test_profiler_subtracts_buckets_not_percentiles(self):
        with tempfile.TemporaryDirectory() as directory:
            d=Path(directory)
            (d/'stats.csv').write_text('profile_start,100,101,1\nprofile_end,1100,1101,1\n')
            header='id,parent_id,name_id,parent_name_id,name,time_between_calls,time_delta_us,count\n'
            (d/'profiler-start.csv').write_text(header+'a,b,n,p,render_displays,0,9000,100\n')
            (d/'profiler-end.csv').write_text(header+'c,d,n,p,render_displays,0,9000,100\n'
                                            'c,d,n,p,render_displays,0,500,100\n')
            self.assertEqual(profiler_window(d,100,1100),(0.5,100))
            (d/'profiler-end.csv').write_text(header+'c,d,n,p,render_displays,0,9000,99\n')
            with self.assertRaises(ValueError): profiler_window(d,100,1100)
            (d/'stats.csv').write_text('profile_start,100,101,1\nprofile_end,1200,1201,1\n')
            with self.assertRaises(ValueError): profiler_window(d,100,1100)

    def test_black_witness_coverage_and_positive_black_detection(self):
        frames=[dict(ns=1,t=100),dict(ns=2,t=117)]
        presents=[dict(ns=1,witness=dict(cost=0xff00)),dict(ns=2,witness=dict(cost=0))]
        self.assertEqual(check_rgb_coverage(frames,presents,100,117),(1,2))
        for bad in (presents[:1],presents+presents[:1],[dict(ns=1,witness=None),presents[1]]):
            with self.assertRaises(ValueError): check_rgb_coverage(frames,bad,100,117)
        # Incompleteness must not conceal a black frame that was actually observed.
        self.assertEqual(observed_black_frames(frames,presents[1:],100,117),1)

    def test_verifier_reports_black_failure_even_when_other_frame_is_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            d=Path(directory)
            (d/'meta.json').write_text(json.dumps(dict(warmup_s=0,measure_s=2,preview_mode='display')))
            lines=['schema,3','ready,0']
            seq=0
            for i in range(1,121):
                for kind in (1,3,4):
                    if i==5 and kind==4:
                        continue
                    seq+=1
                    value=0 if kind!=4 or i==20 else 65280
                    lines.append(f'sample,{kind},{seq},{i*16666667},{i*16.666667},{value},0')
            lines.append(f'integrity,{seq},{seq},0')
            (d/'stats.csv').write_text('\n'.join(lines)+'\n')
            problems,pending,values,rate=evaluate(d,'33','C',d)
            self.assertTrue(any('1 observed black' in p for p in problems))
            self.assertTrue(any('coverage incomplete' in p for p in pending))


if __name__=='__main__':
    unittest.main()
