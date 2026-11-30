// Bounded local experimental binary transport; no client role/permit fields.
#include <sddl.h>
#include <vector>
#include <cstdint>
#pragma pack(push,1)
struct SessionFrame {char magic[8];uint32_t operation,flags;char session[37];uint64_t generation;int64_t revision,value;};
#pragma pack(pop)
static_assert(sizeof(SessionFrame)==77,"lab_frame_size");
static HANDLE pipe_handle=INVALID_HANDLE_VALUE;
static OVERLAPPED accept_io={};
static bool pipe_connected=false,pipe_accept_pending=false;
static obs_data_t *expected_peer=nullptr;
static std::string server_instance,pipe_name;
static unsigned verified_connections=0,grant_ordinal=0,request_count=0,poll_count=0;
static bool grant_consumed=false;
static ULONGLONG reject_deadline=0;
static PeerSession session_entry;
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
 auto *d=A.obs_data_create();A.obs_data_set_string(d,"reason",reason.c_str());A.obs_data_set_string(d,"server_incarnation",server_instance.c_str());A.obs_data_set_string(d,"connection_session_id",session_entry.id.c_str());A.obs_data_set_int(d,"binding_generation",generation);A.obs_data_set_int(d,"updates",updates);A.obs_data_set_int(d,"request_index",request_count);A.obs_data_set_bool(d,"write_permit",session_entry.permit);A.obs_data_set_bool(d,"capture_ok",capture_ok);std::string raw=A.obs_data_get_json(d);A.obs_data_release(d);DWORD sent=0;pipe_io(true,(void *)raw.data(),(DWORD)raw.size(),sent);
}
static void drop_connection() {if(session_entry.peer){CloseHandle(session_entry.peer);session_entry.peer=nullptr;}session_entry.permit=false;current_session=nullptr;session_entry.id.clear();if(pipe_connected)DisconnectNamedPipe(pipe_handle);pipe_connected=false;pipe_accept_pending=false;reject_deadline=0;ResetEvent(accept_io.hEvent);}
static bool pipe_init() {
 auto *policy=A.obs_data_create_from_json_file(getenv("YX_C02S_POLICY"));if(!policy)return false;expected_peer=A.obs_data_get_obj(policy,"expected_peer");grant_ordinal=(unsigned)A.obs_data_get_int(policy,"grant_connection_ordinal");A.obs_data_release(policy);if(!expected_peer || grant_ordinal!=2)return false;
 auto *self=native_identity(GetCurrentProcess(),GetCurrentProcessId());if(!self)return false;std::string logon=text(self,"logon_sid");A.obs_data_release(self);
 std::string sddl="D:P(A;;0x120183;;;"+logon+")";PSECURITY_DESCRIPTOR sd=nullptr;if(!ConvertStringSecurityDescriptorToSecurityDescriptorA(sddl.c_str(),SDDL_REVISION_1,&sd,nullptr))return false;
 SECURITY_ATTRIBUTES sa={sizeof(sa),sd,FALSE};pipe_name=getenv("YX_C02S_PIPE");server_instance=fresh_id();if(!uuid(server_instance)){LocalFree(sd);return false;}
 pipe_handle=CreateNamedPipeA(pipe_name.c_str(),PIPE_ACCESS_DUPLEX|FILE_FLAG_OVERLAPPED|FILE_FLAG_FIRST_PIPE_INSTANCE,PIPE_TYPE_MESSAGE|PIPE_READMODE_MESSAGE|PIPE_WAIT|PIPE_REJECT_REMOTE_CLIENTS,1,16384,16384,0,&sa);LocalFree(sd);if(pipe_handle==INVALID_HANDLE_VALUE)return false;
 accept_io.hEvent=CreateEventW(nullptr,TRUE,FALSE,nullptr);record("pipe_created","explicit_logon_DACL;remote_rejected;first_instance");return accept_io.hEvent!=nullptr;
}
static void pipe_stop(){if(pipe_handle!=INVALID_HANDLE_VALUE){CancelIoEx(pipe_handle,nullptr);if(pipe_accept_pending){DWORD done=0;GetOverlappedResult(pipe_handle,&accept_io,&done,TRUE);}drop_connection();CloseHandle(pipe_handle);pipe_handle=INVALID_HANDLE_VALUE;}if(accept_io.hEvent){CloseHandle(accept_io.hEvent);accept_io.hEvent=nullptr;}if(expected_peer){A.obs_data_release(expected_peer);expected_peer=nullptr;}}
static void CALLBACK session_poll(HWND,UINT,UINT_PTR,DWORD) {
 ++poll_count;
 if(poll_count==1)check("session_gpu_baseline",capture_pixels("session-baseline",0));
 if(GetFileAttributesA(getenv("YX_C02S_STOP"))!=INVALID_FILE_ATTRIBUTES || poll_count>1000){A.obs_frontend_save();close_host();return;}
 if(!pipe_connected){
  if(!pipe_accept_pending){BOOL ok=ConnectNamedPipe(pipe_handle,&accept_io);DWORD error=ok?0:GetLastError();if(!ok && error!=ERROR_IO_PENDING && error!=ERROR_PIPE_CONNECTED){record("pipe_error","accept");close_host();return;}pipe_accept_pending=error==ERROR_IO_PENDING;if(error==ERROR_PIPE_CONNECTED || ok)SetEvent(accept_io.hEvent);}
  if(WaitForSingleObject(accept_io.hEvent,0)!=WAIT_OBJECT_0)return;
  DWORD transferred=0;if(pipe_accept_pending && !GetOverlappedResult(pipe_handle,&accept_io,&transferred,FALSE)){record("pipe_error","accept_completion");close_host();return;}pipe_connected=true;pipe_accept_pending=false;
  ULONG pid=0;HANDLE process=nullptr;obs_data_t *identity=nullptr;if(GetNamedPipeClientProcessId(pipe_handle,&pid)){process=OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION|SYNCHRONIZE,FALSE,pid);if(process)identity=native_identity(process,pid);}
  bool match=process && identity && matches_peer(identity) && WaitForSingleObject(process,0)==WAIT_TIMEOUT;
  if(identity){record(match?"peer_verified":"peer_rejected",A.obs_data_get_json(identity));A.obs_data_release(identity);}
  if(!match){if(process)CloseHandle(process);pipe_reply("peer_mismatch");reject_deadline=GetTickCount64()+500;return;}
  session_entry.peer=process;session_entry.id=fresh_id();++verified_connections;session_entry.permit=!grant_consumed && verified_connections==grant_ordinal;if(session_entry.permit)grant_consumed=true;current_session=&session_entry;record("session_open",session_entry.id+";ordinal="+std::to_string(verified_connections)+";permit="+(session_entry.permit?"true":"false"));pipe_reply("hello");return;
 }
 if(reject_deadline){DWORD n=0;if(!PeekNamedPipe(pipe_handle,nullptr,0,nullptr,&n,nullptr) || GetTickCount64()>=reject_deadline)drop_connection();return;}
 DWORD available=0,left=0;if(!PeekNamedPipe(pipe_handle,nullptr,0,nullptr,&available,&left)){record("session_disconnect",session_entry.id);drop_connection();return;}if(!available)return;
 if(left!=sizeof(SessionFrame)){session_entry.permit=false;pipe_reply("invalid_frame_length");drop_connection();return;}
 SessionFrame frame={};DWORD received=0;if(!pipe_io(false,&frame,sizeof(frame),received)){drop_connection();return;}++request_count;
 std::string reason;
 if(memcmp(frame.magic,"YXCS3A01",8) || frame.flags || frame.generation>0xffffffffULL || frame.session[36]!=0 || (frame.operation!=1 && frame.operation!=2)){session_entry.permit=false;reason="invalid_frame";}
 else if(session_entry.id!=frame.session)reason="stale_session";
 else if(!session_entry.peer || WaitForSingleObject(session_entry.peer,0)!=WAIT_TIMEOUT){session_entry.permit=false;reason="peer_exited";}
 else if(frame.operation==2)reason="observation";
 else reason=submit((unsigned)frame.generation,frame.revision,frame.value);
 record("session_request",std::to_string(request_count)+";"+reason);bool pixels=capture_pixels(("request-"+std::to_string(request_count)).c_str(),updates?1:0);check("session_gpu_request_capture",pixels);pipe_reply(reason,pixels);
}
