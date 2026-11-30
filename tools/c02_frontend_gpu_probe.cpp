// New-project disposable frontend Adapter. No ID generation in load/save/query.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <rpc.h>
#include <cstdio>
#include <cstring>
#include <string>
#include <obs-module.h>
#include <obs-frontend-api.h>
OBS_DECLARE_MODULE()
MODULE_EXPORT const char *obs_module_description(void) {return "C02 isolated readonly context adapter";}
MODULE_EXPORT const char *obs_module_name(void) {return "C02 GPU Context Integration";}
#define CORE_API(X) X(obs_data_create) X(obs_data_release) X(obs_data_get_obj) X(obs_data_set_obj) X(obs_data_get_string) X(obs_data_set_string) X(obs_data_get_int) X(obs_data_set_int) X(obs_data_set_bool) X(obs_data_get_json) X(obs_data_create_from_json_file) X(obs_source_get_settings) X(obs_source_update) X(obs_source_get_uuid) X(obs_source_get_id) X(obs_source_get_ref) X(obs_source_release) X(obs_source_enum_filters) X(obs_register_source_s) X(obs_source_skip_video_filter) X(bfree) X(obs_get_version_string)
#define FRONT_API(X) X(obs_frontend_add_event_callback) X(obs_frontend_remove_event_callback) X(obs_frontend_add_preload_callback) X(obs_frontend_remove_preload_callback) X(obs_frontend_add_save_callback) X(obs_frontend_remove_save_callback) X(obs_frontend_get_current_scene) X(obs_frontend_get_current_scene_collection) X(obs_frontend_set_current_scene_collection) X(obs_frontend_save) X(obs_frontend_get_main_window_handle)
struct Api {
#define FIELD(n) decltype(&::n) n=nullptr;
 CORE_API(FIELD) FRONT_API(FIELD)
#undef FIELD
} A;
static FILE *log_file;
static obs_data_t *loaded_metadata=nullptr;
static std::string current_id,current_install,expected_id,expected_install,expected_source,expected_filter;
static bool ready=false, loaded=false,finished=false;
static unsigned generation=0,updates=0,checks=0,failures=0,phase=0;
static unsigned bound_generation=0;
static DWORD owner_thread;
static bool native_permit=false;
static UINT_PTR timer_id;
static bool uuid(const std::string &s) {UUID id;return s.size()==36 && UuidFromStringA((RPC_CSTR)s.c_str(),&id)==RPC_S_OK;}
static std::string text(obs_data_t *d,const char *k) {return d?A.obs_data_get_string(d,k):"";}
static std::string collection() {char *n=A.obs_frontend_get_current_scene_collection();std::string s=n?n:"";if(n)A.bfree(n);return s;}
static void record(const char *kind,const std::string &detail) {
 auto *d=A.obs_data_create();A.obs_data_set_string(d,"kind",kind);A.obs_data_set_string(d,"detail",detail.c_str());A.obs_data_set_string(d,"context",current_id.c_str());A.obs_data_set_string(d,"collection",collection().c_str());A.obs_data_set_int(d,"generation",generation);A.obs_data_set_int(d,"updates",updates);A.obs_data_set_int(d,"phase",phase);A.obs_data_set_int(d,"thread",GetCurrentThreadId());A.obs_data_set_int(d,"pid",GetCurrentProcessId());A.obs_data_set_bool(d,"ready",ready);fprintf(log_file,"%s\n",A.obs_data_get_json(d));fflush(log_file);A.obs_data_release(d);
}
static void check(const char *name,bool ok) {++checks;if(!ok)++failures;record(ok?"check_pass":"check_FAIL",name);}
static void invalidate(const char *why) {ready=false;loaded=false;native_permit=false;++generation;current_id.clear();current_install.clear();record("invalidate",why);}
static void preload(obs_data_t *d,bool,void *) {
 invalidate("preload");if(loaded_metadata)A.obs_data_release(loaded_metadata);loaded_metadata=A.obs_data_get_obj(d,"yx_c02_context");auto *own=loaded_metadata;current_id=text(own,"obs_context_id");current_install=text(own,"installation_id");loaded=true;record("preload","observed_only_no_ID_creation");
}
static void save_observer(obs_data_t *d,bool saving,void *) {
 if(saving && loaded_metadata)A.obs_data_set_obj(d,"yx_c02_context",loaded_metadata); // Preserve loaded metadata fields; never invent IDs.
 auto *own=A.obs_data_get_obj(d,"yx_c02_context");std::string id=text(own,"obs_context_id");if(own)A.obs_data_release(own);
 record(saving?"save_observer":"load_observer",id.empty()?"metadata_absent_not_repaired":"metadata_present_not_modified");
}
struct Scan {unsigned count=0;obs_source_t *target=nullptr;};
static void visit(obs_source_t *,obs_source_t *filter,void *opaque) {auto &s=*static_cast<Scan *>(opaque);if(!strcmp(A.obs_source_get_id(filter),"c02-gpu-filter")){++s.count;if(!s.target)s.target=A.obs_source_get_ref(filter);}}
// Disk scan checks ambiguity in a declared inventory, not frontend currency.
static unsigned context_count(bool &readable,bool &active_match) {
 readable=true;active_match=false;unsigned count=0;std::string dir=getenv("YX_C02C_SCENES"),pattern=dir+"/*.json";WIN32_FIND_DATAA data;HANDLE find=FindFirstFileA(pattern.c_str(),&data);if(find==INVALID_HANDLE_VALUE){readable=false;return 0;}
 do {if(data.dwFileAttributes&FILE_ATTRIBUTE_DIRECTORY)continue;auto *d=A.obs_data_create_from_json_file((dir+"/"+data.cFileName).c_str());if(!d){readable=false;break;}auto *modules=A.obs_data_get_obj(d,"modules");auto *own=modules?A.obs_data_get_obj(modules,"yx_c02_context"):nullptr;
 if(text(own,"obs_context_id")==current_id){++count;if(text(d,"name")==collection() && text(own,"installation_id")==current_install)active_match=true;}
 if(own)A.obs_data_release(own);if(modules)A.obs_data_release(modules);A.obs_data_release(d);
 }while(FindNextFileA(find,&data));DWORD end=GetLastError();FindClose(find);if(end!=ERROR_NO_MORE_FILES)readable=false;return count;
}
static std::string submit(unsigned lease_generation,long long wanted_revision,long long value) {
 // Called only on native UI owner. Never accepts a client ready/capability flag.
 if(GetCurrentThreadId()!=owner_thread)return "wrong_owner";
 bool permitted=native_permit;native_permit=false;
 if(!ready || !loaded)return "context_unavailable";
 if(!uuid(current_id) || !uuid(current_install))return "context_unknown";
 if(lease_generation!=generation)return "stale_generation";
 auto *anchor=A.obs_data_create_from_json_file(getenv("YX_C02C_ANCHOR"));std::string installation=text(anchor,"installation_id");if(anchor)A.obs_data_release(anchor);
 auto *registry=A.obs_data_create_from_json_file(getenv("YX_C02C_REGISTRY"));std::string registered=text(registry,"obs_context_id"),registered_install=text(registry,"installation_id");if(registry)A.obs_data_release(registry);
 if(!uuid(installation) || installation!=expected_install || current_install!=installation || registered_install!=installation || registered!=current_id || current_id!=expected_id)return "unregistered_identity";
 bool readable,active_match;unsigned count=context_count(readable,active_match);if(!readable || count!=1 || !active_match)return "context_inventory_conflict";
 auto *parent=A.obs_frontend_get_current_scene();if(!parent)return "source_unavailable";Scan scan;A.obs_source_enum_filters(parent,visit,&scan);
 auto *settings=scan.target?A.obs_source_get_settings(scan.target):nullptr;
 std::string reason="binding_mismatch";
 if(expected_source==A.obs_source_get_uuid(parent) && scan.count==1 && uuid(text(settings,"p4_filter_instance_id")) && expected_filter==text(settings,"p4_filter_instance_id")) {
  if(!permitted)reason="blocked";
  else if(value!=0 && value!=11 && value!=22 && value!=33)reason="payload";
  else if(A.obs_data_get_int(settings,"lab_revision")!=wanted_revision)reason="revision";
  else {auto *change=A.obs_data_create();A.obs_data_set_int(change,"lab_value",value);A.obs_data_set_int(change,"lab_revision",wanted_revision+1);A.obs_source_update(scan.target,change);A.obs_data_release(change);++updates;reason="applied";}
 }
 if(settings)A.obs_data_release(settings);if(scan.target)A.obs_source_release(scan.target);A.obs_source_release(parent);return reason;
}
static long long value() {auto *p=A.obs_frontend_get_current_scene();if(!p)return -1;Scan s;A.obs_source_enum_filters(p,visit,&s);auto *d=s.target?A.obs_source_get_settings(s.target):nullptr;long long v=d?A.obs_data_get_int(d,"lab_value"):-1;if(d)A.obs_data_release(d);if(s.target)A.obs_source_release(s.target);A.obs_source_release(p);return v;}
#include "c02_frontend_gpu_render.inc"
static const char *filter_name(void *) {return "C02 original GPU gain test filter";}
static void close_host() {KillTimer(nullptr,timer_id);finished=true;record("summary",std::to_string(checks)+" checks; "+std::to_string(failures)+" failed");PostMessageW((HWND)A.obs_frontend_get_main_window_handle(),WM_CLOSE,0,0);}
static void CALLBACK tick(HWND,UINT,UINT_PTR,DWORD) {
 if(phase==0) {
  check("frontend_current_registered_context",ready && current_id==expected_id && current_install==expected_install);bound_generation=generation;
  check("gpu_baseline",capture_pixels("baseline",0));native_permit=true;
  check("exact_binding_actual_update",submit(bound_generation,0,11)=="applied" && value()==11 && updates==1);
  check("gpu_first_update",capture_pixels("applied",1));A.obs_frontend_save();++phase;
 } else if(phase==1) {
  check("save_does_not_change_generation",generation==bound_generation);
  bool cloned=CopyFileA(getenv("YX_C02C_ACTIVE"),getenv("YX_C02C_CLONE"),TRUE)!=0;check("duplicate_fixture_created",cloned);
  bool readable,active_match;unsigned duplicates=context_count(readable,active_match);record("inventory_count",std::to_string(duplicates));check("actual_duplicate_context_count_two",readable && active_match && duplicates==2);
  native_permit=true;std::string r=submit(bound_generation,1,22);record("attempt",r);check("duplicate_context_blocks_write",r=="context_inventory_conflict" && value()==11 && updates==1);
  check("gpu_duplicate_rejection",capture_pixels("duplicate_rejected",1));check("remove_only_own_clone",DeleteFileA(getenv("YX_C02C_CLONE"))!=0);++phase;A.obs_frontend_set_current_scene_collection(getenv("YX_C02C_B_NAME"));
 } else if(phase==2) {
  check("unknown_context_not_created_on_load",ready && current_id.empty());check("gpu_unknown_before",capture_pixels("unknown_before",0,false));native_permit=true;std::string r=submit(bound_generation,0,22);record("attempt",r);check("unknown_context_blocks_write",r=="context_unknown" && updates==1);
  check("gpu_unknown_rejection",capture_pixels("unknown_rejected",0,false));A.obs_frontend_save();++phase;
 } else if(phase==3) {
  check("unknown_context_not_created_on_save",current_id.empty());++phase;A.obs_frontend_set_current_scene_collection(getenv("YX_C02C_A_NAME"));
 } else if(phase==4) {
  check("switch_back_real_preload_restores_identity",ready && current_id==expected_id);
  check("gpu_returned_saved_state",capture_pixels("returned",1));std::string r=submit(bound_generation,1,22);record("attempt",r);check("old_generation_still_rejected_after_return",r=="stale_generation" && value()==11 && updates==1);
  check("gpu_stale_rejection",capture_pixels("stale_rejected",1));bound_generation=generation;native_permit=true;check("explicit_fixture_rebind_can_update",submit(bound_generation,1,33)=="applied" && value()==33 && updates==2);check("gpu_rebound_update",capture_pixels("rebound",2));A.obs_frontend_save();++phase;
 } else {std::string r=submit(bound_generation,2,22);record("attempt",r);check("default_blocked_after_permit_consumed",r=="blocked" && updates==2);check("gpu_blocked_rejection",capture_pixels("blocked",2));check("final_value_and_updates",value()==33 && updates==2);close_host();}
}
static void event(obs_frontend_event e,void *) {
 if(e==OBS_FRONTEND_EVENT_SCENE_COLLECTION_CHANGING || e==OBS_FRONTEND_EVENT_SCENE_COLLECTION_CLEANUP || e==OBS_FRONTEND_EVENT_EXIT) {
  if(e==OBS_FRONTEND_EVENT_SCENE_COLLECTION_CLEANUP && loaded_metadata){A.obs_data_release(loaded_metadata);loaded_metadata=nullptr;}
  invalidate(e==OBS_FRONTEND_EVENT_SCENE_COLLECTION_CHANGING?"changing":e==OBS_FRONTEND_EVENT_SCENE_COLLECTION_CLEANUP?"cleanup":"exit");
  if(!finished && phase>0){unsigned before=updates;std::string r=submit(bound_generation,0,99);record("event_attempt",r);check("lifecycle_event_rejects_before_mutation",r=="context_unavailable" && before==updates);}
 }
 if(e==OBS_FRONTEND_EVENT_SCENE_COLLECTION_CHANGED || e==OBS_FRONTEND_EVENT_FINISHED_LOADING) {ready=loaded;record("frontend_ready",e==OBS_FRONTEND_EVENT_FINISHED_LOADING?"finished_loading":"collection_changed");}
 if(e==OBS_FRONTEND_EVENT_FINISHED_LOADING && !timer_id)timer_id=SetTimer(nullptr,0,250,tick);
}
#define RESOLVE(module,n) A.n=reinterpret_cast<decltype(A.n)>(GetProcAddress(module,#n));if(!A.n)return false;
bool obs_module_load() {
 if(!getenv("YX_C02C_ISOLATED") || strcmp(getenv("YX_C02C_ISOLATED"),"1"))return false;
 HMODULE core=GetModuleHandleW(L"obs.dll"),frontend=GetModuleHandleW(L"obs-frontend-api.dll");if(!core || !frontend)return false;
#define RC(n) RESOLVE(core,n)
 CORE_API(RC)
#define RF(n) RESOLVE(frontend,n)
 FRONT_API(RF)
 auto *r=A.obs_data_create_from_json_file(getenv("YX_C02C_BINDING"));if(!r)return false;expected_id=text(r,"obs_context_id");expected_install=text(r,"installation_id");expected_source=text(r,"obs_source_uuid");expected_filter=text(r,"filter_instance_id");A.obs_data_release(r);
 if(!uuid(expected_id)||!uuid(expected_install)||!uuid(expected_source)||!uuid(expected_filter))return false;
 log_file=fopen(getenv("YX_C02C_LOG"),"w");if(!log_file)return false;owner_thread=GetCurrentThreadId();
 struct obs_source_info info={};info.id="c02-gpu-filter";info.type=OBS_SOURCE_TYPE_FILTER;info.output_flags=OBS_SOURCE_VIDEO;info.get_name=filter_name;info.create=gpu_create;info.destroy=gpu_destroy;info.update=gpu_update;info.video_render=gpu_filter_render;info.output_flags=OBS_SOURCE_VIDEO|OBS_SOURCE_SRGB;info.video_get_color_space=gpu_space;A.obs_register_source_s(&info,sizeof(info));
 if(!gpu_init(core))return false;
 struct obs_source_info input={};input.id="c02-gpu-input";input.type=OBS_SOURCE_TYPE_INPUT;input.output_flags=OBS_SOURCE_VIDEO|OBS_SOURCE_CUSTOM_DRAW|OBS_SOURCE_SRGB;input.get_name=gpu_input_name;input.create=gpu_input_create;input.destroy=gpu_input_destroy;input.get_width=gpu_width;input.get_height=gpu_height;input.video_render=gpu_input_render;input.video_get_color_space=gpu_space;A.obs_register_source_s(&input,sizeof(input));
 A.obs_frontend_add_preload_callback(preload,nullptr);A.obs_frontend_add_save_callback(save_observer,nullptr);A.obs_frontend_add_event_callback(event,nullptr);record("module_load",A.obs_get_version_string());HMODULE self=nullptr;char path[MAX_PATH]={};if(!GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS|GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,reinterpret_cast<LPCSTR>(&record),&self) || !GetModuleFileNameA(self,path,MAX_PATH))return false;record("loaded_binary",path);return true;
}
void obs_module_unload() {if(!log_file)return;A.obs_frontend_remove_event_callback(event,nullptr);A.obs_frontend_remove_preload_callback(preload,nullptr);A.obs_frontend_remove_save_callback(save_observer,nullptr);if(timer_id)KillTimer(nullptr,timer_id);if(loaded_metadata){A.obs_data_release(loaded_metadata);loaded_metadata=nullptr;}record("gpu_live_filters",std::to_string(live_filters.load()));gpu_shutdown();record("module_unload","normal");fclose(log_file);log_file=nullptr;}
