// Preserves actual native command correlation via real frontend module save/load.
static obs_data_t *loaded_journal=nullptr;
static bool journal_compatible=true;
static std::map<std::string,NativeReceipt> saved_candidates;
static std::string host_completion_pin;
static std::map<std::string,std::pair<long long,std::string>> saved_origins;
static std::string state_digest(const JsonValue &binding,const std::string &input,long long revision,long long value) {
 return native_sha("native-command-state-v0-lab\n{\"binding\":"+canonical_json(binding)+",\"input_semantics_hash\":"+quote_json(input)+",\"result_revision\":"+std::to_string(revision)+",\"result_value\":"+std::to_string(value)+"}");
}
static void journal_preload(obs_data_t *data,bool,void *) {
 if(loaded_journal)A.obs_data_release(loaded_journal);loaded_journal=A.obs_data_get_obj(data,"yx_c02_command_journal");saved_candidates.clear();saved_origins.clear();journal_compatible=true;
 if(!loaded_journal){record("journal_load","absent_no_inference");return;}
 try {auto j=StrictJson{std::string(A.obs_data_get_json(loaded_journal))}.parse();require_json(js(j,"schema")=="native-command-journal-v1-lab");auto &entries=item(j,"entries");require_json(entries.kind==JsonValue::Object);
  for(auto &entry:entries.object){auto &r=entry.second;auto &request=item(r,"original_request");validate_request(request);require_json(js(request,"operation")=="submit" && js(request,"action")=="set_scratch" && entry.first==js(request,"command_id"));auto &binding=item(request,"requested_binding");JsonValue semantic;semantic.kind=JsonValue::Object;for(auto k:{"action","compatibility","expected_revision","input_semantics_hash","payload","requested_binding"})semantic.object[k]=item(request,k);auto hash=native_sha(std::string(request_schema)+"\n"+canonical_json(semantic));require_json(ji(request,"expected_revision")<9223372036854775807LL);auto &payload=item(request,"payload");long long a=ji(payload,"a");require_json(ji(payload,"b")==0 && (a==0||a==25||a==50||a==100) && ji(r,"result_value")== (a==50?11:a==25?33:a==100?0:22));require_json(hash==js(r,"request_hash") && ji(r,"result_revision")==ji(request,"expected_revision")+1 && js(r,"result_state_hash")==state_digest(binding,js(request,"input_semantics_hash"),ji(r,"result_revision"),ji(r,"result_value")));
   NativeReceipt candidate;candidate.command=entry.first;candidate.hash=hash;candidate.revision=ji(r,"result_revision");candidate.value=ji(r,"result_value");candidate.original=canonical_json(request);candidate.state_hash=js(r,"result_state_hash");candidate.restored=true;candidate.resolved=true;require_json(ji(r,"writer_pid")>0 && canonical_uuid(js(r,"writer_incarnation")));saved_origins[canonical_json(binding)+"\n"+candidate.command]={ji(r,"writer_pid"),js(r,"writer_incarnation")};saved_candidates.emplace(canonical_json(binding)+"\n"+candidate.command,std::move(candidate));
  }record("journal_load","validated_saved_candidates="+std::to_string(saved_candidates.size()));
 }catch(const std::exception &){saved_candidates.clear();saved_origins.clear();journal_compatible=false;record("journal_load","invalid_unknown_no_migration");}
}
static void journal_save(obs_data_t *data,bool saving,void *) {
 if(!saving)return;
 if(!journal_compatible){if(loaded_journal)A.obs_data_set_obj(data,"yx_c02_command_journal",loaded_journal);record("journal_save","incompatible_preserved_no_migration");return;}
 if(readonly_proof_mode){if(loaded_journal)A.obs_data_set_obj(data,"yx_c02_command_journal",loaded_journal);record("journal_save","readonly_preserve_no_new_evidence");return;}
 auto *journal=A.obs_data_create();auto *entries=loaded_journal?A.obs_data_get_obj(loaded_journal,"entries"):nullptr;if(!entries)entries=A.obs_data_create();A.obs_data_set_string(journal,"schema","native-command-journal-v1-lab");A.obs_data_set_int(journal,"writer_pid",GetCurrentProcessId());A.obs_data_set_string(journal,"server_incarnation",server_instance.c_str());
 unsigned count=0;for(auto &entry:receipts){auto &r=entry.second;if(!r.resolved||!r.gpu_verified)continue;auto *d=A.obs_data_create(),*request=A.obs_data_create_from_json(r.original.c_str());A.obs_data_set_obj(d,"original_request",request);A.obs_data_release(request);A.obs_data_set_int(d,"writer_pid",GetCurrentProcessId());A.obs_data_set_string(d,"writer_incarnation",server_instance.c_str());A.obs_data_set_string(d,"request_hash",r.hash.c_str());A.obs_data_set_int(d,"result_revision",r.revision);A.obs_data_set_int(d,"result_value",r.value);A.obs_data_set_string(d,"result_state_hash",r.state_hash.c_str());A.obs_data_set_obj(entries,r.command.c_str(),d);A.obs_data_release(d);++count;}
 A.obs_data_set_obj(journal,"entries",entries);A.obs_data_release(entries);A.obs_data_set_obj(data,"yx_c02_command_journal",journal);A.obs_data_release(journal);record("journal_save","native_receipts="+std::to_string(count));
}
static void journal_cleanup(obs_frontend_event e,void *) {if(e==OBS_FRONTEND_EVENT_SCENE_COLLECTION_CLEANUP && loaded_journal){A.obs_data_release(loaded_journal);loaded_journal=nullptr;saved_candidates.clear();saved_origins.clear();}}
static bool journal_init(){auto *policy=A.obs_data_create_from_json_file(getenv("YX_C02S_POLICY"));if(!policy)return false;readonly_proof_mode=A.obs_data_get_bool(policy,"read_only");host_completion_pin=text(policy,"completion_pin");A.obs_data_release(policy);return host_completion_pin.empty()||sha_text(host_completion_pin);}
static std::string lookup_saved(const JsonValue &request,const std::string &key,const std::string &hash,bool) {
 if(!journal_compatible)return "journal_unavailable";
 auto found=saved_candidates.find(key);if(found==saved_candidates.end())return "absent";auto &r=found->second;if(r.hash!=hash)return "command_conflict";
 auto original_request=StrictJson{r.original}.parse();if(js(original_request,"input_semantics_hash")!=trusted_input_hash)return "saved_candidate_divergent";
 if(js(request,"operation")=="submit" && js(request,"input_semantics_hash")!=trusted_input_hash)return "saved_candidate_divergent";
 bool current_matches=current_revision()==r.revision && value()==r.value;
 r.save_confirmed=false;
 if(!host_completion_pin.empty())try{FILE *file=fopen(getenv("YX_C02P_COMPLETION"),"rb");if(!file)throw std::runtime_error("completion_missing");std::string raw;char bytes[4096];size_t n;while((n=fread(bytes,1,sizeof(bytes),file))!=0 && raw.size()<=65536)raw.append(bytes,n);fclose(file);require_json(raw.size()<=65536 && native_sha(raw)==host_completion_pin);auto p=StrictJson{raw}.parse();auto original=StrictJson{r.original}.parse();require_json(js(p,"schema")=="native-command-completion-v0-lab" && canonical_json(item(p,"binding"))==canonical_json(item(original,"requested_binding")) && js(p,"command_id")==r.command && js(p,"request_hash")==r.hash && js(p,"input_semantics_hash")==trusted_input_hash && js(p,"persistence_scope")=="process_restart_readback");require_json(saved_origins.count(key) && ji(p,"writer_pid")==saved_origins.at(key).first && ji(p,"reader_pid")!=ji(p,"writer_pid"));auto &result=item(p,"result");require_json(ji(result,"revision")==r.revision && ji(result,"value")==r.value && js(result,"state_hash")==r.state_hash);r.save_confirmed=true;}catch(const std::exception &){record("completion_read","missing_or_divergent_unknown");}
 if(!r.save_confirmed && !current_matches){reply_receipt=nullptr;return "historical_unconfirmed";}
 if(r.save_confirmed)r.gpu_verified=true;reply_receipt=&r;return r.save_confirmed?"save_confirmed_process_restart":"saved_candidate";
}
