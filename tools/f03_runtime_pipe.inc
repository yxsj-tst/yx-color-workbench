// Bounded local experimental binary transport; no client role/permit fields.
#include <sddl.h>
#include <vector>
#include <cstdint>
#pragma pack(push,1)
struct SessionHeader {char magic[8];char session[37];uint64_t generation;uint32_t length;};
#pragma pack(pop)
static_assert(sizeof(SessionHeader)==57,"lab_header_size");
static HANDLE pipe_handle=INVALID_HANDLE_VALUE;
static OVERLAPPED accept_io={};
static bool pipe_connected=false,pipe_accept_pending=false;
static obs_data_t *expected_peer=nullptr;
static std::string pipe_name;
static unsigned verified_connections=0,grant_ordinal=0,request_count=0,poll_count=0;
static std::set<unsigned> issued_grants;
static ULONGLONG reject_deadline=0;
static PeerSession session_entry;
static uint64_t runtime_request_generation=0;
struct PendingRequest {bool active=false,paused=false;std::string raw,input;unsigned lease=0;};
static PendingRequest pending_request;
static std::string response_fault;
static unsigned response_fault_request=0;
static std::string fresh_id(){UUID id;RPC_CSTR p=nullptr;if(UuidCreate(&id)!=RPC_S_OK || UuidToStringA(&id,&p)!=RPC_S_OK)return "";std::string s=(char *)p;RpcStringFreeA(&p);return s;}
static std::string sid_string(PSID sid) {LPSTR s=nullptr;if(!ConvertSidToStringSidA(sid,&s))return "";std::string out=s;LocalFree(s);return out;}
static std::string utf8_path(const wchar_t *s){int n=WideCharToMultiByte(CP_UTF8,0,s,-1,nullptr,0,nullptr,nullptr);if(n<=0)return "";std::vector<char> v(n);WideCharToMultiByte(CP_UTF8,0,s,-1,v.data(),n,nullptr,nullptr);return v.data();}
static std::vector<uint8_t> token_info(HANDLE token,TOKEN_INFORMATION_CLASS kind) {DWORD size=0;GetTokenInformation(token,kind,nullptr,0,&size);if(!size || size>65536)return {};std::vector<uint8_t> data(size);if(!GetTokenInformation(token,kind,data.data(),size,&size))return {};return data;}
static obs_data_t *native_identity(HANDLE process,DWORD pid) {
 HANDLE token=nullptr;if(!OpenProcessToken(process,TOKEN_QUERY,&token))return nullptr;
 auto user=token_info(token,TokenUser),groups=token_info(token,TokenGroups),stats=token_info(token,TokenStatistics),terminal=token_info(token,TokenSessionId),integrity=token_info(token,TokenIntegrityLevel);CloseHandle(token);
 if(user.empty()||groups.empty()||stats.empty()||terminal.empty()||integrity.empty())return nullptr;
 std::string logon;auto *g=(TOKEN_GROUPS *)groups.data();for(DWORD i=0;i<g->GroupCount;++i)if((g->Groups[i].Attributes&SE_GROUP_LOGON_ID)==SE_GROUP_LOGON_ID)logon=sid_string(g->Groups[i].Sid);
 if(logon.empty())return nullptr;FILETIME created,exited,kernel,cpu;if(!GetProcessTimes(process,&created,&exited,&kernel,&cpu))return nullptr;
 wchar_t image[32768];DWORD len=32768;if(!QueryFullProcessImageNameW(process,0,image,&len))return nullptr;
 auto *d=A.obs_data_create();A.obs_data_set_int(d,"pid",pid);A.obs_data_set_int(d,"creation_time",(uint64_t(created.dwHighDateTime)<<32)|created.dwLowDateTime);A.obs_data_set_string(d,"user_sid",sid_string(((TOKEN_USER *)user.data())->User.Sid).c_str());A.obs_data_set_string(d,"logon_sid",logon.c_str());
 auto auth=((TOKEN_STATISTICS *)stats.data())->AuthenticationId;char hex[17]={};for(unsigned i=0;i<8;++i)snprintf(hex+i*2,3,"%02x",((unsigned char *)&auth)[i]);A.obs_data_set_string(d,"authentication_id",hex);A.obs_data_set_int(d,"terminal_session",*(DWORD *)terminal.data());PSID sid=((TOKEN_MANDATORY_LABEL *)integrity.data())->Label.Sid;A.obs_data_set_int(d,"integrity_rid",*GetSidSubAuthority(sid,*GetSidSubAuthorityCount(sid)-1));A.obs_data_set_string(d,"image_path",utf8_path(image).c_str());return d;
}
static bool matches_peer(obs_data_t *actual) {
 if(!actual)return false;for(auto k:{"pid","creation_time","terminal_session","integrity_rid"})if(A.obs_data_get_int(actual,k)!=A.obs_data_get_int(expected_peer,k))return false;
 for(auto k:{"user_sid","logon_sid","authentication_id"})if(text(actual,k)!=text(expected_peer,k))return false;
 std::string a=text(actual,"image_path"),b=text(expected_peer,"image_path");for(char &c:a)c=(char)tolower((unsigned char)c);for(char &c:b)c=(char)tolower((unsigned char)c);return a==b;
}
static bool pipe_io(bool write,void *buffer,DWORD size,DWORD &done) {
 OVERLAPPED io={};io.hEvent=CreateEventW(nullptr,TRUE,FALSE,nullptr);if(!io.hEvent)return false;
 BOOL ok=write?WriteFile(pipe_handle,buffer,size,&done,&io):ReadFile(pipe_handle,buffer,size,&done,&io);
 if(!ok && GetLastError()==ERROR_IO_PENDING){if(WaitForSingleObject(io.hEvent,100)!=WAIT_OBJECT_0){CancelIoEx(pipe_handle,&io);GetOverlappedResult(pipe_handle,&io,&done,TRUE);ok=FALSE;}else ok=GetOverlappedResult(pipe_handle,&io,&done,FALSE);}
 CloseHandle(io.hEvent);return ok && done==size;
}
static void pipe_reply(const std::string &reason,bool capture_ok=false) {
 if(reply_is_query && (reason=="binding_mismatch" || reason=="command_conflict" || reason=="not_found")){
  auto *d=A.obs_data_create();A.obs_data_set_string(d,"schema","yx-color-workbench.native-response.v3-lab");A.obs_data_set_int(d,"version",3);A.obs_data_set_string(d,"kind","query_rejected");A.obs_data_set_string(d,"request_id",reply_request_id.c_str());A.obs_data_set_string(d,"command_id",reply_command_id.c_str());A.obs_data_set_string(d,"reason",reason.c_str());A.obs_data_set_string(d,"server_incarnation",server_instance.c_str());A.obs_data_set_string(d,"connection_session_id",session_entry.id.c_str());A.obs_data_set_int(d,"request_binding_generation",runtime_request_generation);A.obs_data_set_int(d,"binding_generation",generation);A.obs_data_set_int(d,"request_index",request_count);A.obs_data_set_bool(d,"observation_available",false);std::string raw=A.obs_data_get_json(d);A.obs_data_release(d);DWORD sent=0;pipe_io(true,(void *)raw.data(),(DWORD)raw.size(),sent);return;
 }
 auto *d=A.obs_data_create();A.obs_data_set_string(d,"schema","yx-color-workbench.native-response.v3-lab");A.obs_data_set_int(d,"version",3);A.obs_data_set_string(d,"kind",reason=="hello"?"hello":"command");A.obs_data_set_string(d,"command_id",reply_command_id.c_str());A.obs_data_set_string(d,"input_semantics_hash",trusted_input_hash.c_str());auto *binding=A.obs_data_create();A.obs_data_set_string(binding,"installation_id",expected_install.c_str());A.obs_data_set_string(binding,"obs_context_id",expected_id.c_str());A.obs_data_set_string(binding,"obs_source_uuid",expected_source.c_str());A.obs_data_set_string(binding,"filter_instance_id",expected_filter.c_str());A.obs_data_set_obj(d,"bound_binding",binding);A.obs_data_release(binding);A.obs_data_set_string(d,"request_id",reply_request_id.c_str());A.obs_data_set_string(d,"request_hash",reply_request_hash.c_str());bool verified=current_session && current_session==&session_entry && session_entry.peer && WaitForSingleObject(session_entry.peer,0)==WAIT_TIMEOUT;long long observed=verified?current_revision():-1;A.obs_data_set_bool(d,"observation_available",observed>=0);if(observed>=0){A.obs_data_set_int(d,"observed_revision",observed);A.obs_data_set_int(d,"observed_value",value());JsonValue b;b.kind=JsonValue::Object;for(auto k:{"installation_id","obs_context_id","obs_source_uuid","filter_instance_id"}){b.object[k].kind=JsonValue::String;}b.object["installation_id"].string=expected_install;b.object["obs_context_id"].string=expected_id;b.object["obs_source_uuid"].string=expected_source;b.object["filter_instance_id"].string=expected_filter;A.obs_data_set_string(d,"observed_state_hash",state_digest(b,trusted_input_hash,observed,value()).c_str());std::string oid=fresh_id();A.obs_data_set_string(d,"observation_id",oid.c_str());}
 if(verified && reply_receipt){auto *r=A.obs_data_create();A.obs_data_set_string(r,"command_id",reply_receipt->command.c_str());A.obs_data_set_string(r,"request_hash",reply_receipt->hash.c_str());A.obs_data_set_int(r,"result_revision",reply_receipt->revision);A.obs_data_set_int(r,"result_value",reply_receipt->value);A.obs_data_set_string(r,"execution_status",reply_receipt->restored?"saved_command_observed":"native_update_applied");A.obs_data_set_string(r,"persistence_status",reply_receipt->save_confirmed?"save_confirmed_process_restart":"unconfirmed");A.obs_data_set_string(r,"persistence_scope",reply_receipt->save_confirmed?"process_restart_readback":"none");A.obs_data_set_string(r,"result_state_hash",reply_receipt->state_hash.c_str());A.obs_data_set_string(r,"gpu_verification_scope",reply_receipt->restored?(reply_receipt->save_confirmed?"pinned_original_result":"current_loaded_state"):"native_execution");A.obs_data_set_bool(r,"gpu_verified",reply_receipt->gpu_verified);A.obs_data_set_obj(d,"receipt",r);A.obs_data_release(r);}
 A.obs_data_set_string(d,"reason",reason.c_str());A.obs_data_set_string(d,"server_incarnation",server_instance.c_str());A.obs_data_set_string(d,"connection_session_id",session_entry.id.c_str());A.obs_data_set_int(d,"request_binding_generation",runtime_request_generation);A.obs_data_set_int(d,"binding_generation",generation);A.obs_data_set_int(d,"updates",updates);A.obs_data_set_int(d,"request_index",request_count);A.obs_data_set_bool(d,"write_permit",session_entry.permit);A.obs_data_set_bool(d,"capture_ok",capture_ok);bool inject=reason!="hello" && request_count==response_fault_request && !response_fault.empty();
 if(inject){if(response_fault=="unknown_version")A.obs_data_set_int(d,"version",999);else if(response_fault=="missing_field")A.obs_data_unset_user_value(d,"observation_available");else if(response_fault=="contradictory_receipt"){auto *r=A.obs_data_get_obj(d,"receipt");if(r){A.obs_data_set_string(r,"persistence_scope","none");A.obs_data_release(r);}}else if(response_fault=="wrong_request_id")A.obs_data_set_string(d,"request_id",fresh_id().c_str());record("response_fault",response_fault);}
 std::string raw=A.obs_data_get_json(d);A.obs_data_release(d);if(inject && response_fault=="duplicate_key")raw.insert(raw.find_last_of('}'),",\"version\":1");DWORD sent=0;pipe_io(true,(void *)raw.data(),(DWORD)raw.size(),sent);
}
static void drop_connection() {if(session_entry.peer){CloseHandle(session_entry.peer);session_entry.peer=nullptr;}session_entry.permit=false;current_session=nullptr;session_entry.id.clear();if(pipe_connected)DisconnectNamedPipe(pipe_handle);pipe_connected=false;pipe_accept_pending=false;reject_deadline=0;ResetEvent(accept_io.hEvent);}
static bool pipe_init() {
 auto *policy=A.obs_data_create_from_json_file(getenv("YX_C02S_POLICY"));if(!policy)return false;expected_peer=A.obs_data_get_obj(policy,"expected_peer");grant_ordinal=(unsigned)A.obs_data_get_int(policy,"grant_connection_ordinal");A.obs_data_release(policy);if(!expected_peer || grant_ordinal!=2)return false;auto *input_policy=A.obs_data_create_from_json_file(getenv("YX_C02S_POLICY"));trusted_input_hash=text(input_policy,"input_semantics_hash");long long second=A.obs_data_get_int(input_policy,"second_grant_connection_ordinal");response_fault=text(input_policy,"response_fault");response_fault_request=(unsigned)A.obs_data_get_int(input_policy,"response_fault_request");A.obs_data_release(input_policy);if(!sha_text(trusted_input_hash)||second!=4)return false;
 auto *self=native_identity(GetCurrentProcess(),GetCurrentProcessId());if(!self)return false;std::string logon=text(self,"logon_sid");A.obs_data_release(self);
 std::string sddl="D:P(A;;0x120183;;;"+logon+")";PSECURITY_DESCRIPTOR sd=nullptr;if(!ConvertStringSecurityDescriptorToSecurityDescriptorA(sddl.c_str(),SDDL_REVISION_1,&sd,nullptr))return false;
 SECURITY_ATTRIBUTES sa={sizeof(sa),sd,FALSE};pipe_name=getenv("YX_C02S_PIPE");server_instance=fresh_id();if(!uuid(server_instance)){LocalFree(sd);return false;}
 pipe_handle=CreateNamedPipeA(pipe_name.c_str(),PIPE_ACCESS_DUPLEX|FILE_FLAG_OVERLAPPED|FILE_FLAG_FIRST_PIPE_INSTANCE,PIPE_TYPE_MESSAGE|PIPE_READMODE_MESSAGE|PIPE_WAIT|PIPE_REJECT_REMOTE_CLIENTS,1,16384,131072,0,&sa);LocalFree(sd);if(pipe_handle==INVALID_HANDLE_VALUE)return false;
 accept_io.hEvent=CreateEventW(nullptr,TRUE,FALSE,nullptr);record("pipe_created","explicit_logon_DACL;remote_rejected;first_instance");return accept_io.hEvent!=nullptr;
}
static void pipe_stop(){if(pipe_handle!=INVALID_HANDLE_VALUE){CancelIoEx(pipe_handle,nullptr);if(pipe_accept_pending){DWORD done=0;GetOverlappedResult(pipe_handle,&accept_io,&done,TRUE);}drop_connection();CloseHandle(pipe_handle);pipe_handle=INVALID_HANDLE_VALUE;}if(accept_io.hEvent){CloseHandle(accept_io.hEvent);accept_io.hEvent=nullptr;}if(expected_peer){A.obs_data_release(expected_peer);expected_peer=nullptr;}}
static void finish_runtime_request(const std::string &reason){
 record("session_request",std::to_string(request_count)+";"+reason);current_revision();long long raw=raw_revision();bool pixels=false;if(raw>=0){pixels=capture_pixels(("request-"+std::to_string(request_count)).c_str(),raw);check("session_gpu_request_capture",pixels);}else record("capture_unavailable","no_current_bound_target");
 if((reason=="executed" || reason=="saved_candidate") && reply_receipt)reply_receipt->gpu_verified=pixels;pipe_reply(reason,pixels);
}
static void CALLBACK session_poll(HWND,UINT,UINT_PTR,DWORD) {
 ++poll_count;
 if(poll_count==1)check("session_gpu_baseline",capture_pixels("session-baseline",current_revision()));
 if(GetFileAttributesA(getenv("YX_C02S_STOP"))!=INVALID_FILE_ATTRIBUTES || poll_count>1000){A.obs_frontend_save();close_host();return;}
 runtime_controls();runtime_probe();
 if(pending_request.active){
  if(pending_request.paused && !runtime_file("resume"))return;
  runtime_queued_input=pending_request.input;record("owner_dequeue",runtime_queued_input);std::string reason=dispatch_json(pending_request.raw,pending_request.lease);pending_request.active=false;finish_runtime_request(reason);return;
 }
 if(!pipe_connected){
  if(!pipe_accept_pending){BOOL ok=ConnectNamedPipe(pipe_handle,&accept_io);DWORD error=ok?0:GetLastError();if(!ok && error!=ERROR_IO_PENDING && error!=ERROR_PIPE_CONNECTED){record("pipe_error","accept");close_host();return;}pipe_accept_pending=error==ERROR_IO_PENDING;if(error==ERROR_PIPE_CONNECTED || ok)SetEvent(accept_io.hEvent);}
  if(WaitForSingleObject(accept_io.hEvent,0)!=WAIT_OBJECT_0)return;
  DWORD transferred=0;if(pipe_accept_pending && !GetOverlappedResult(pipe_handle,&accept_io,&transferred,FALSE)){record("pipe_error","accept_completion");close_host();return;}pipe_connected=true;pipe_accept_pending=false;
  reply_is_query=false;reply_receipt=nullptr;reply_request_id.clear();reply_request_hash.clear();reply_command_id.clear();ULONG pid=0;HANDLE process=nullptr;obs_data_t *identity=nullptr;if(GetNamedPipeClientProcessId(pipe_handle,&pid)){process=OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION|SYNCHRONIZE,FALSE,pid);if(process)identity=native_identity(process,pid);}
  bool match=process && identity && matches_peer(identity) && WaitForSingleObject(process,0)==WAIT_TIMEOUT;
  if(identity){record(match?"peer_verified":"peer_rejected",A.obs_data_get_json(identity));A.obs_data_release(identity);}
  if(!match){if(process)CloseHandle(process);pipe_reply("peer_mismatch");reject_deadline=GetTickCount64()+500;return;}
  reply_receipt=nullptr;reply_request_hash.clear();reply_request_id.clear();reply_command_id.clear();session_entry.peer=process;session_entry.id=fresh_id();++verified_connections;runtime_request_generation=generation;session_entry.permit=!runtime_revoked && !readonly_proof_mode && verified_connections==grant_ordinal && !issued_grants.count(verified_connections);if(session_entry.permit)issued_grants.insert(verified_connections);current_session=&session_entry;record("session_open",session_entry.id+";ordinal="+std::to_string(verified_connections)+";permit="+(session_entry.permit?"true":"false"));pipe_reply("hello");return;
 }
 if(reject_deadline){DWORD n=0;if(!PeekNamedPipe(pipe_handle,nullptr,0,nullptr,&n,nullptr) || GetTickCount64()>=reject_deadline)drop_connection();return;}
 DWORD available=0,left=0;if(!PeekNamedPipe(pipe_handle,nullptr,0,nullptr,&available,&left)){record("session_disconnect",session_entry.id);drop_connection();return;}if(!available)return;
 if(left<sizeof(SessionHeader) || left>sizeof(SessionHeader)+65536){session_entry.permit=false;pipe_reply("invalid_frame_length");drop_connection();return;}
 std::vector<uint8_t> bytes(left);DWORD received=0;if(!pipe_io(false,bytes.data(),left,received)){drop_connection();return;}++request_count;SessionHeader header;memcpy(&header,bytes.data(),sizeof(header));runtime_request_generation=header.generation;std::string reason;reply_is_query=false;reply_receipt=nullptr;reply_request_id.clear();reply_request_hash.clear();reply_command_id.clear();
 if(memcmp(header.magic,"YXCS3B01",8) || header.generation>0xffffffffULL || header.session[36]!=0 || header.length!=left-sizeof(header)){session_entry.permit=false;reason="invalid_frame";}
 else if(session_entry.id!=header.session)reason="stale_session";
 else if(!session_entry.peer || WaitForSingleObject(session_entry.peer,0)!=WAIT_TIMEOUT){session_entry.permit=false;reason="peer_exited";}
 else {pending_request={true,request_count==runtime_pause_request,std::string((char *)bytes.data()+sizeof(header),header.length),runtime_input_signature(),(unsigned)header.generation};record("owner_enqueue",pending_request.input);runtime_write("queued-"+std::to_string(request_count),pending_request.raw);return;}
 finish_runtime_request(reason);

}
