// Original test rendering Adapter. Only rendering runs on the video owner.
#include <graphics/vec4.h>
#include <mutex>
#include <map>
#include <atomic>
#include <vector>
#define GPU_API(X) X(obs_enter_graphics) X(obs_leave_graphics) X(obs_queue_task) X(obs_get_video_frame_time) X(obs_source_get_width) X(obs_source_get_height) X(obs_source_video_render) X(obs_source_process_filter_begin_with_color_space) X(obs_source_process_filter_tech_end) X(gs_texture_create) X(gs_texture_destroy) X(gs_effect_create_from_file) X(gs_effect_destroy) X(gs_effect_get_param_by_name) X(gs_effect_set_texture_srgb) X(gs_effect_set_texture) X(gs_effect_set_float) X(gs_effect_loop) X(gs_draw_sprite) X(gs_get_linear_srgb) X(gs_set_linear_srgb) X(gs_enable_framebuffer_srgb) X(gs_framebuffer_srgb_enabled) X(gs_blend_state_push) X(gs_blend_state_pop) X(gs_enable_blending) X(gs_texrender_create) X(gs_texrender_destroy) X(gs_texrender_begin_with_color_space) X(gs_texrender_end) X(gs_texrender_get_texture) X(gs_matrix_push) X(gs_matrix_pop) X(gs_matrix_identity) X(gs_ortho) X(gs_set_viewport) X(gs_enable_depth_test) X(gs_set_cull_mode) X(gs_clear) X(gs_stagesurface_create) X(gs_stagesurface_destroy) X(gs_stage_texture) X(gs_stagesurface_map) X(gs_stagesurface_unmap)
struct GraphicsApi {
#define GF(n) decltype(&::n) n=nullptr;
 GPU_API(GF)
#undef GF
} G;
static gs_effect_t *input_effect=nullptr,*gain_effect=nullptr;
static gs_texture_t *input_texture=nullptr;
static std::atomic<unsigned> filter_draws{0},filter_ends{0},source_draws{0},begin_failures{0},live_filters{0};
static std::atomic<uint64_t> source_render_frame{0};
struct GpuFilter {obs_source_t *source;long long value=0,revision=0;float gain=1;unsigned callbacks=0;};
static std::mutex gpu_filter_mutex;
static std::map<obs_source_t *,GpuFilter *> gpu_filters;
static float fixture_gain(long long value) {return value==0?1.0f:value==11?.5f:value==33?.25f:0.0f;}
static void gpu_update(void *opaque,obs_data_t *settings) {auto *f=(GpuFilter *)opaque;f->value=A.obs_data_get_int(settings,"lab_value");f->revision=A.obs_data_get_int(settings,"lab_revision");f->gain=fixture_gain(f->value);++f->callbacks;}
static void *gpu_create(obs_data_t *settings,obs_source_t *source) {auto *f=new GpuFilter{source};gpu_update(f,settings);std::lock_guard<std::mutex> lock(gpu_filter_mutex);gpu_filters[source]=f;++live_filters;return f;}
static void gpu_destroy(void *opaque) {auto *f=(GpuFilter *)opaque;{std::lock_guard<std::mutex> lock(gpu_filter_mutex);gpu_filters.erase(f->source);}delete f;--live_filters;}
static const char *gpu_input_name(void *) {return "C02 original synthetic input";}
static void *gpu_input_create(obs_data_t *,obs_source_t *s) {return s;}
static void gpu_input_destroy(void *) {}
static uint32_t gpu_width(void *) {return 17;}
static uint32_t gpu_height(void *) {return 9;}
static gs_color_space gpu_space(void *,size_t,const gs_color_space *) {return GS_CS_SRGB;}
static void gpu_input_render(void *,gs_effect_t *) {
 ++source_draws;source_render_frame=G.obs_get_video_frame_time();bool old=G.gs_framebuffer_srgb_enabled();G.gs_enable_framebuffer_srgb(G.gs_get_linear_srgb());G.gs_blend_state_push();G.gs_enable_blending(false);
 auto *image=G.gs_effect_get_param_by_name(input_effect,"image");if(G.gs_get_linear_srgb())G.gs_effect_set_texture_srgb(image,input_texture);else G.gs_effect_set_texture(image,input_texture);
 while(G.gs_effect_loop(input_effect,"IdentityPixels"))G.gs_draw_sprite(input_texture,0,17,9);
 G.gs_blend_state_pop();G.gs_enable_framebuffer_srgb(old);
}
static void gpu_filter_render(void *opaque,gs_effect_t *) {
 auto *f=(GpuFilter *)opaque;++filter_draws;
 if(!G.obs_source_process_filter_begin_with_color_space(f->source,GS_RGBA,GS_CS_SRGB,OBS_NO_DIRECT_RENDERING)){++begin_failures;return;}
 G.gs_blend_state_push();G.gs_enable_blending(false);G.gs_effect_set_float(G.gs_effect_get_param_by_name(gain_effect,"lab_gain"),f->gain);
 G.obs_source_process_filter_tech_end(f->source,gain_effect,17,9,"IdentityPixels");G.gs_blend_state_pop();++filter_ends;
}
static bool gpu_init(HMODULE core) {
#define GR(n) G.n=reinterpret_cast<decltype(G.n)>(GetProcAddress(core,#n));if(!G.n)return false;
 GPU_API(GR)
#undef GR
 FILE *file=fopen(getenv("YX_C02C_PIXELS"),"rb");if(!file)return false;std::vector<uint8_t> pixels(17*9*4);bool ok=fread(pixels.data(),1,pixels.size(),file)==pixels.size() && fgetc(file)==EOF;fclose(file);if(!ok)return false;
 G.obs_enter_graphics();char *error=nullptr;input_effect=G.gs_effect_create_from_file(getenv("YX_C02C_INPUT_EFFECT"),&error);if(error){A.bfree(error);error=nullptr;}gain_effect=G.gs_effect_create_from_file(getenv("YX_C02C_GAIN_EFFECT"),&error);if(error)A.bfree(error);const uint8_t *data[]={pixels.data()};input_texture=G.gs_texture_create(17,9,GS_RGBA,1,data,0);G.obs_leave_graphics();
 return input_effect && gain_effect && input_texture;
}
struct CaptureJob {obs_source_t *parent,*filter;GpuFilter *data;long long revision;std::string label;bool done=false,ok=false;uint64_t time=0;unsigned draws=0,ends=0,inputs=0,failures=0,callbacks=0,input_total=0;uint64_t input_time=0;float gain=1;long long actual_revision=0;DWORD thread=0;};
static uint64_t previous_capture_time=0;
static bool gpu_dump(obs_source_t *source,const std::string &path) {
 bool linear=G.gs_set_linear_srgb(true),fb=G.gs_framebuffer_srgb_enabled();auto *target=G.gs_texrender_create(GS_RGBA,GS_ZS_NONE);
 if(!target || !G.gs_texrender_begin_with_color_space(target,17,9,GS_CS_SRGB)){if(target)G.gs_texrender_destroy(target);G.gs_set_linear_srgb(linear);G.gs_enable_framebuffer_srgb(fb);return false;}
 G.gs_matrix_push();G.gs_matrix_identity();G.gs_ortho(0,17,0,9,-100,100);G.gs_set_viewport(0,0,17,9);G.gs_enable_framebuffer_srgb(true);G.gs_enable_depth_test(false);G.gs_set_cull_mode(GS_NEITHER);G.gs_blend_state_push();G.gs_enable_blending(false);vec4 clear={};G.gs_clear(GS_CLEAR_COLOR,&clear,1,0);G.obs_source_video_render(source);G.gs_blend_state_pop();G.gs_matrix_pop();G.gs_texrender_end(target);
 auto *stage=G.gs_stagesurface_create(17,9,GS_RGBA);bool ok=false;uint8_t *bytes=nullptr;uint32_t pitch=0;
 if(stage){G.gs_stage_texture(stage,G.gs_texrender_get_texture(target));if(G.gs_stagesurface_map(stage,&bytes,&pitch)){FILE *out=fopen(path.c_str(),"wb");if(out){ok=pitch>=17*4;for(unsigned y=0;y<9 && ok;++y)ok=fwrite(bytes+y*pitch,1,17*4,out)==17*4;ok=fclose(out)==0 && ok;}G.gs_stagesurface_unmap(stage);}G.gs_stagesurface_destroy(stage);}
 G.gs_texrender_destroy(target);G.gs_set_linear_srgb(linear);G.gs_enable_framebuffer_srgb(fb);return ok;
}
static void gpu_capture_job(void *opaque) {
 auto &c=*(CaptureJob *)opaque;c.time=G.obs_get_video_frame_time();if(c.time<=previous_capture_time || (c.data && c.data->revision!=c.revision))return;
 c.thread=GetCurrentThreadId();unsigned draws=filter_draws,ends=filter_ends,inputs=source_draws,failures=begin_failures;G.obs_enter_graphics();std::string prefix=std::string(getenv("YX_C02C_OUTPUT"))+"/"+c.label;
 c.ok=gpu_dump(c.parent,prefix+"-first.bin") && gpu_dump(c.parent,prefix+"-repeat.bin");G.obs_leave_graphics();c.draws=filter_draws-draws;c.ends=filter_ends-ends;c.inputs=source_draws-inputs;c.failures=begin_failures-failures;c.input_total=source_draws;c.input_time=source_render_frame;
 if(c.data){c.gain=c.data->gain;c.actual_revision=c.data->revision;c.callbacks=c.data->callbacks;}c.done=true;
}
static bool capture_pixels(const char *label,long long revision,bool filtered=true) {
 auto *parent=A.obs_frontend_get_current_scene();if(!parent)return false;Scan scan;A.obs_source_enum_filters(parent,visit,&scan);GpuFilter *data=nullptr;
 if(scan.target){std::lock_guard<std::mutex> lock(gpu_filter_mutex);auto i=gpu_filters.find(scan.target);if(i!=gpu_filters.end())data=i->second;}
 CaptureJob c{parent,scan.target,data,revision,label};bool correct_target=filtered?(scan.count==1 && data):(scan.count==0);ULONGLONG end=GetTickCount64()+5000;
 while(correct_target && !c.done && GetTickCount64()<end){G.obs_queue_task(OBS_TASK_GRAPHICS,gpu_capture_job,&c,true);if(!c.done)Sleep(1);}
 bool ok=correct_target && c.done && c.ok && c.input_total>0 && c.input_time==c.time && !c.failures && (filtered?(c.draws>0 && c.draws==c.ends):(c.draws==0));
 auto *d=A.obs_data_create();A.obs_data_set_string(d,"kind","gpu_capture");A.obs_data_set_string(d,"label",label);A.obs_data_set_int(d,"frame_time",c.time);A.obs_data_set_int(d,"video_thread",c.thread);A.obs_data_set_int(d,"ui_thread",GetCurrentThreadId());A.obs_data_set_int(d,"pid",GetCurrentProcessId());A.obs_data_set_int(d,"updates",updates);A.obs_data_set_int(d,"generation",generation);A.obs_data_set_int(d,"revision",c.actual_revision);A.obs_data_set_int(d,"gain_code",int(c.gain*100));A.obs_data_set_int(d,"filter_calls",c.draws);A.obs_data_set_int(d,"filter_ends",c.ends);A.obs_data_set_int(d,"input_draws",c.inputs);A.obs_data_set_int(d,"input_draws_total",c.input_total);A.obs_data_set_int(d,"input_frame_time",c.input_time);A.obs_data_set_int(d,"callbacks",c.callbacks);A.obs_data_set_bool(d,"ok",ok);fprintf(log_file,"%s\n",A.obs_data_get_json(d));fflush(log_file);A.obs_data_release(d);
 if(ok)previous_capture_time=c.time;if(scan.target)A.obs_source_release(scan.target);A.obs_source_release(parent);return ok;
}
static void gpu_shutdown() {G.obs_enter_graphics();if(input_texture)G.gs_texture_destroy(input_texture);if(input_effect)G.gs_effect_destroy(input_effect);if(gain_effect)G.gs_effect_destroy(gain_effect);G.obs_leave_graphics();}
