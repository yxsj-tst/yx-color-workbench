// Private host controls. Not request fields or production authorization.
static std::atomic<uint64_t> runtime_input_event_epoch{0},runtime_target_event_epoch{0};
static obs_source_t *runtime_watched_parent=nullptr;
static signal_handler_t *runtime_scene_signals=nullptr;
static void runtime_input_event(void *,calldata_t *){++runtime_input_event_epoch;}
static void runtime_watch(){if(runtime_scene_signals)return;runtime_watched_parent=A.obs_get_source_by_uuid(expected_source.c_str());if(runtime_watched_parent){runtime_scene_signals=A.obs_source_get_signal_handler(runtime_watched_parent);A.signal_handler_connect(runtime_scene_signals,"item_add",runtime_input_event,nullptr);A.signal_handler_connect(runtime_scene_signals,"item_remove",runtime_input_event,nullptr);}}
static std::string runtime_input_uuid,runtime_other_uuid,runtime_last_scope;
static unsigned runtime_pause_request=0;
static bool runtime_target_applied=false,runtime_input_applied=false,runtime_restored=false;
static obs_source_t *runtime_original_input=nullptr,*runtime_replacement=nullptr;
static std::string runtime_dir(){return getenv("YX_C02C_OUTPUT");}
static bool runtime_file(const std::string &n){return GetFileAttributesA((runtime_dir()+"/"+n).c_str())!=INVALID_FILE_ATTRIBUTES;}
static void runtime_write(const std::string &n,const std::string &v){FILE *f=fopen((runtime_dir()+"/"+n).c_str(),"wb");if(f){fwrite(v.data(),1,v.size(),f);fclose(f);}}
struct InputScan {unsigned count=0;obs_source_t *source=nullptr;obs_sceneitem_t *item=nullptr;};
static bool input_visit(obs_scene_t *,obs_sceneitem_t *item,void *opaque){auto &s=*(InputScan *)opaque;auto *p=A.obs_sceneitem_get_source(item);if(p && !strcmp(A.obs_source_get_id(p),"c02-gpu-input")){++s.count;s.source=p;s.item=item;}return true;}
static std::string runtime_input_signature(){
 auto *p=A.obs_frontend_get_current_scene();if(!p)return "";auto *scene=A.obs_scene_from_source(p);InputScan s;if(scene)A.obs_scene_enum_items(scene,input_visit,&s);std::string v;
 if(s.count==1){v=std::string(A.obs_source_get_uuid(p))+"|"+A.obs_source_get_uuid(s.source)+"|"+A.obs_source_get_id(s.source)+"|"+std::to_string(A.obs_source_get_width(s.source))+"x"+std::to_string(A.obs_source_get_height(s.source))+"|"+std::to_string((int)A.obs_source_get_color_space(s.source,0,nullptr));}A.obs_source_release(p);return v;
}
static void runtime_revoke(const std::string &why){runtime_revoked=true;if(current_session)current_session->permit=false;++generation;record("runtime_revoke",why);}
static bool runtime_probe(){
 runtime_watch();
 auto *a=A.obs_data_create_from_json_file(getenv("YX_C02S_ANCHOR"));auto *r=A.obs_data_create_from_json_file(getenv("YX_C02S_REGISTRY"));bool readable=a && r;bool registered=readable && text(a,"installation_id")==expected_install && text(r,"installation_id")==expected_install && text(r,"obs_context_id")==expected_id;if(a)A.obs_data_release(a);if(r)A.obs_data_release(r);
 auto *p=A.obs_frontend_get_current_scene();std::string target=p?A.obs_source_get_uuid(p):"";if(p)A.obs_source_release(p);std::string input=runtime_input_signature();std::string expected=expected_source+"|"+runtime_input_uuid+"|c02-gpu-input|17x9|"+std::to_string((int)GS_CS_SRGB);
 runtime_fault=!readable?"provenance_unavailable":!registered?"unregistered_identity":target!=expected_source?"target_changed":input!=expected?"input_changed":"";
 std::string scope=(readable?"readable":"read_failed")+std::string("|")+target+"|"+input+"|"+runtime_fault+"|input_events="+std::to_string(runtime_input_event_epoch.load())+"|target_events="+std::to_string(runtime_target_event_epoch.load());
 if(runtime_last_scope.empty()){runtime_last_scope=scope;if(!runtime_fault.empty())runtime_revoke(runtime_fault+";"+scope);}
 else if(scope!=runtime_last_scope){runtime_last_scope=scope;runtime_revoke((runtime_fault.empty()?"read_or_scope_recovered":runtime_fault)+";"+scope);}
 if(!readable)record("provenance_read_failed",std::string("anchor=")+(a?"opened":"null")+";registry="+(r?"opened":"null"));
 return runtime_fault.empty();
}
static bool runtime_init(){auto *p=A.obs_data_create_from_json_file(getenv("YX_C02S_POLICY"));if(!p)return false;runtime_input_uuid=text(p,"input_source_uuid");runtime_other_uuid=text(p,"other_scene_uuid");runtime_pause_request=(unsigned)A.obs_data_get_int(p,"pause_request");A.obs_data_release(p);return uuid(runtime_input_uuid)&&uuid(runtime_other_uuid);}
static bool runtime_replace_input(bool restore){
 auto *parent=A.obs_get_source_by_uuid(expected_source.c_str());if(!parent)return false;auto *scene=A.obs_scene_from_source(parent);InputScan scan;if(scene)A.obs_scene_enum_items(scene,input_visit,&scan);bool ok=scene && scan.count==1;
 if(ok && !runtime_original_input)runtime_original_input=A.obs_source_get_ref(scan.source);
 if(ok && !restore && !runtime_replacement)runtime_replacement=A.obs_source_create("c02-gpu-input","F03 controlled replacement",nullptr,nullptr);
 auto *source=restore?runtime_original_input:runtime_replacement;if(ok && source){A.obs_sceneitem_remove(scan.item);auto *item=A.obs_scene_add(scene,source);ok=item!=nullptr;if(item)A.obs_sceneitem_set_alignment(item,OBS_ALIGN_TOP|OBS_ALIGN_LEFT);}else ok=false;
 A.obs_source_release(parent);record("actual_input_transition",runtime_input_signature());return ok;
}
static void runtime_controls(){
 if(runtime_file("apply-target") && !runtime_target_applied){runtime_target_applied=true;auto *s=A.obs_get_source_by_uuid(runtime_other_uuid.c_str());check("actual_target_exists",s!=nullptr);if(s){A.obs_frontend_set_current_scene(s);A.obs_source_release(s);}record("actual_target_transition",runtime_input_signature());runtime_write("target-applied","actual frontend target changed");}
 if(runtime_file("apply-input") && !runtime_input_applied){runtime_input_applied=true;check("actual_input_replaced",runtime_replace_input(false));runtime_write("input-applied",runtime_input_signature());}
 if(runtime_file("restore") && !runtime_restored){runtime_restored=true;if(runtime_target_applied){auto *s=A.obs_get_source_by_uuid(expected_source.c_str());if(s){A.obs_frontend_set_current_scene(s);A.obs_source_release(s);}}if(runtime_input_applied)check("actual_input_restored",runtime_replace_input(true));runtime_write("restored",runtime_input_signature());}
}
static void runtime_cleanup(){if(runtime_scene_signals){A.signal_handler_disconnect(runtime_scene_signals,"item_add",runtime_input_event,nullptr);A.signal_handler_disconnect(runtime_scene_signals,"item_remove",runtime_input_event,nullptr);runtime_scene_signals=nullptr;}if(runtime_watched_parent){A.obs_source_release(runtime_watched_parent);runtime_watched_parent=nullptr;}if(runtime_original_input){A.obs_source_release(runtime_original_input);runtime_original_input=nullptr;}if(runtime_replacement){A.obs_source_release(runtime_replacement);runtime_replacement=nullptr;}}
