"""Versioned historical journal Adapter; normal C01 proof and publisher are reused."""
from native_command_save_service import NativeCommandSaveService
from restore_recovery_service import strict_json
from command_result_codec import require
class NativeHistoricalCommandSaveService(NativeCommandSaveService):
 def _proof(self,query):
  for phase in ('writer','reader_unconfirmed'):
   graph=strict_json((self.root/phase/'final.json').read_bytes());journal=graph['modules']['yx_c02_command_journal'];entry=journal['entries'][query['command_id']]
   require(journal['schema']=='native-command-journal-v1-lab' and entry['writer_pid']==journal['writer_pid'] and entry['writer_incarnation']==journal['server_incarnation'],'journal version/provenance mismatch')
  return super()._proof(query)
