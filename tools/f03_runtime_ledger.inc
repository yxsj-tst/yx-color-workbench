// Strict bounded ASCII request profile and volatile native execution ledger.
#include <stdexcept>
#include <set>
#include <bcrypt.h>
struct JsonValue {enum Kind {Object,String,Integer,Boolean,Null} kind=Null;std::map<std::string,JsonValue> object;std::string string;long long integer=0;};
struct StrictJson {
 const std::string &raw;size_t pos=0;unsigned nodes=0;
 void need(bool ok){if(!ok)throw std::runtime_error("invalid_request");}
 void ws(){while(pos<raw.size() && (raw[pos]==' '||raw[pos]=='\r'||raw[pos]=='\n'||raw[pos]=='\t'))++pos;}
 char take(){need(pos<raw.size());return raw[pos++];}
 std::string str(){need(take()=='"');std::string out;while(true){unsigned char c=take();if(c=='"')break;need(c>=32 && c<128);if(c=='\\'){char e=take();switch(e){case '"':case '\\':case '/':c=e;break;case 'b':c='\b';break;case 'f':c='\f';break;case 'n':c='\n';break;case 'r':c='\r';break;case 't':c='\t';break;case 'u':{unsigned n=0;for(int i=0;i<4;++i){char h=take();need((h>='0'&&h<='9')||(h>='a'&&h<='f')||(h>='A'&&h<='F'));n=n*16+(h<='9'?h-'0':(h|32)-'a'+10);}need(n<128);c=(unsigned char)n;break;}default:need(false);}}out+=(char)c;need(out.size()<=1024);}return out;}
 JsonValue value(unsigned depth){need(depth<=8 && ++nodes<=256);ws();need(pos<raw.size());JsonValue v;
 if(raw[pos]=='{'){v.kind=JsonValue::Object;++pos;ws();if(pos<raw.size()&&raw[pos]=='}'){++pos;return v;}while(true){ws();need(pos<raw.size()&&raw[pos]=='"');auto key=str();ws();need(take()==':');auto child=value(depth+1);need(v.object.emplace(key,std::move(child)).second && v.object.size()<=64);ws();char c=take();if(c=='}')break;need(c==',');}return v;}
 if(raw[pos]=='"'){v.kind=JsonValue::String;v.string=str();return v;}
 if(raw.compare(pos,4,"true")==0 || raw.compare(pos,5,"false")==0){v.kind=JsonValue::Boolean;pos+=raw[pos]=='t'?4:5;return v;}
 if(raw.compare(pos,4,"null")==0){pos+=4;return v;}
 size_t begin=pos;if(raw[pos]=='-')++pos;need(pos<raw.size() && raw[pos]>='0'&&raw[pos]<='9');if(raw[pos]=='0')++pos;else while(pos<raw.size()&&raw[pos]>='0'&&raw[pos]<='9')++pos;
 v.kind=JsonValue::Integer;v.integer=std::stoll(raw.substr(begin,pos-begin));return v;
 }
 JsonValue parse(){need(!raw.empty()&&raw.size()<=65536);auto v=value(0);ws();need(pos==raw.size());return v;}
};
static void require_json(bool b){if(!b)throw std::runtime_error("invalid_request");}
static const JsonValue &item(const JsonValue &v,const char *k){require_json(v.kind==JsonValue::Object && v.object.count(k));return v.object.at(k);}
static std::string js(const JsonValue &v,const char *k){auto &s=item(v,k);require_json(s.kind==JsonValue::String);return s.string;}
static long long ji(const JsonValue &v,const char *k){auto &n=item(v,k);require_json(n.kind==JsonValue::Integer);return n.integer;}
static void keys(const JsonValue &v,std::initializer_list<const char *> expected){require_json(v.kind==JsonValue::Object && v.object.size()==expected.size());for(auto k:expected)require_json(v.object.count(k)!=0);}
static bool canonical_uuid(const std::string &s){if(s.size()!=36)return false;for(size_t i=0;i<s.size();++i){if(i==8||i==13||i==18||i==23){if(s[i]!='-')return false;}else if(!((s[i]>='0'&&s[i]<='9')||(s[i]>='a'&&s[i]<='f')))return false;}return true;}
static bool sha_text(const std::string &s){if(s.size()!=64)return false;for(char c:s)if(!((c>='0'&&c<='9')||(c>='a'&&c<='f')))return false;return true;}
static std::string quote_json(const std::string &s){std::string out="\"";for(unsigned char c:s){switch(c){case '"':out+="\\\"";break;case '\\':out+="\\\\";break;case '\b':out+="\\b";break;case '\f':out+="\\f";break;case '\n':out+="\\n";break;case '\r':out+="\\r";break;case '\t':out+="\\t";break;default:if(c<32||c>=127){char b[7];snprintf(b,sizeof(b),"\\u%04x",c);out+=b;}else out+=(char)c;}}return out+'"';}
static std::string canonical_json(const JsonValue &v){if(v.kind==JsonValue::String)return quote_json(v.string);if(v.kind==JsonValue::Integer)return std::to_string(v.integer);require_json(v.kind==JsonValue::Object);std::string out="{";for(auto &p:v.object){if(out.size()>1)out+=",";out+=quote_json(p.first)+":"+canonical_json(p.second);}return out+"}";}
static std::string native_sha(const std::string &s){BCRYPT_ALG_HANDLE alg=nullptr;BCRYPT_HASH_HANDLE hash=nullptr;unsigned char bytes[32];bool ok=BCryptOpenAlgorithmProvider(&alg,BCRYPT_SHA256_ALGORITHM,nullptr,0)>=0;if(ok)ok=BCryptCreateHash(alg,&hash,nullptr,0,nullptr,0,0)>=0;if(ok)ok=BCryptHashData(hash,(PUCHAR)s.data(),(ULONG)s.size(),0)>=0;if(ok)ok=BCryptFinishHash(hash,bytes,32,0)>=0;if(hash)BCryptDestroyHash(hash);if(alg)BCryptCloseAlgorithmProvider(alg,0);if(!ok)throw std::runtime_error("hash_unavailable");char out[65]={};for(unsigned i=0;i<32;++i)snprintf(out+i*2,3,"%02x",bytes[i]);return out;}
static const char *request_schema="yx-color-workbench.scratch-command-request.v0-draft";
static void validate_request(const JsonValue &v){auto op=js(v,"operation");require_json(op=="submit"||op=="query");
 if(op=="submit")keys(v,{"schema","operation","request_id","command_id","requested_binding","input_semantics_hash","compatibility","expected_revision","action","payload"});else keys(v,{"schema","operation","request_id","command_id","requested_binding","expected_request_hash"});
 require_json(js(v,"schema")==request_schema && canonical_uuid(js(v,"request_id")));auto command=js(v,"command_id");require_json(!command.empty()&&command.size()<=63);for(char c:command)require_json((c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')||c=='_'||c=='-');
 auto &binding=item(v,"requested_binding");keys(binding,{"installation_id","obs_context_id","obs_source_uuid","filter_instance_id"});for(auto k:{"installation_id","obs_context_id","obs_source_uuid","filter_instance_id"})require_json(canonical_uuid(js(binding,k)));
 if(op=="query"){require_json(sha_text(js(v,"expected_request_hash")));return;}
 require_json(sha_text(js(v,"input_semantics_hash")) && ji(v,"expected_revision")>=0);auto &compat=item(v,"compatibility");keys(compat,{"parameter_schema","algorithm"});for(auto k:{"parameter_schema","algorithm"}){auto s=js(compat,k);require_json(!s.empty()&&s.size()<=64);}
 auto action=js(v,"action");auto &payload=item(v,"payload");if(action=="set_scratch"){keys(payload,{"a","b"});require_json(ji(payload,"a")>=0&&ji(payload,"a")<=100&&ji(payload,"b")>=0&&ji(payload,"b")<=100);}else{require_json(action=="restore_scratch");keys(payload,{"target_resource_id","target_sha256","protection_resource_id","protection_sha256"});require_json(canonical_uuid(js(payload,"target_resource_id"))&&canonical_uuid(js(payload,"protection_resource_id"))&&js(payload,"target_resource_id")!=js(payload,"protection_resource_id")&&sha_text(js(payload,"target_sha256"))&&sha_text(js(payload,"protection_sha256")));}
}
struct NativeReceipt {std::string command,hash;long long revision=0,value=0;bool gpu_verified=false,resolved=false,restored=false,save_confirmed=false;std::string original,state_hash;};
static std::map<std::string,NativeReceipt> receipts;
static NativeReceipt *reply_receipt=nullptr;
static std::string reply_request_id,reply_request_hash,reply_command_id;
static std::string trusted_input_hash;
static long long raw_revision(){auto *p=A.obs_frontend_get_current_scene();if(!p)return -1;Scan s;A.obs_source_enum_filters(p,visit,&s);auto *d=s.target?A.obs_source_get_settings(s.target):nullptr;bool exact=ready && loaded && current_id==expected_id && current_install==expected_install && expected_source==A.obs_source_get_uuid(p) && s.count==1 && d && text(d,"p4_filter_instance_id")==expected_filter;long long n=exact?A.obs_data_get_int(d,"lab_revision"):-1;if(d)A.obs_data_release(d);if(s.target)A.obs_source_release(s.target);A.obs_source_release(p);return n;}
static long long current_revision(){return runtime_probe()?raw_revision():-1;}
static std::string lookup_saved(const JsonValue &,const std::string &,const std::string &,bool);
static bool readonly_proof_mode=false,reply_is_query=false;
static std::string dispatch_json(const std::string &raw,unsigned lease_generation){
 reply_is_query=false;reply_receipt=nullptr;reply_request_id.clear();reply_request_hash.clear();reply_command_id.clear();bool execution_started=false;
 try {
  auto v=StrictJson{raw}.parse();validate_request(v);reply_request_id=js(v,"request_id");reply_command_id=js(v,"command_id");reply_is_query=js(v,"operation")=="query";auto &binding=item(v,"requested_binding");
  if(js(binding,"installation_id")!=expected_install || js(binding,"obs_context_id")!=expected_id || js(binding,"obs_source_uuid")!=expected_source || js(binding,"filter_instance_id")!=expected_filter)return "binding_mismatch";
  if(!ready || !loaded || current_id!=expected_id || current_install!=expected_install)return "observation_unavailable";
  bool query=js(v,"operation")=="query";std::string hash;
  if(query)hash=js(v,"expected_request_hash");else{JsonValue semantic;semantic.kind=JsonValue::Object;for(auto k:{"action","compatibility","expected_revision","input_semantics_hash","payload","requested_binding"})semantic.object[k]=item(v,k);hash=native_sha(std::string(request_schema)+"\n"+canonical_json(semantic));}
  reply_request_hash=hash;std::string key=canonical_json(binding)+"\n"+js(v,"command_id");auto old=receipts.find(key);
  if(old!=receipts.end()){if(old->second.hash!=hash)return "command_conflict";if(!old->second.resolved)return "execution_unknown";reply_receipt=&old->second;return query?"known_receipt":"duplicate_receipt";}
  std::string restored=lookup_saved(v,key,hash,query);if(restored!="absent")return restored;
  if(query)return "not_found";
  if(readonly_proof_mode)return "blocked_readonly";
  auto &compat=item(v,"compatibility");if(js(compat,"algorithm")!="no-render-v0"||js(compat,"parameter_schema")!="scratch-product-v0"||js(v,"input_semantics_hash")!=trusted_input_hash)return "input_or_compatibility";
  if(js(v,"action")!="set_scratch")return "unsupported_action";
  auto &payload=item(v,"payload");long long a=ji(payload,"a"),b=ji(payload,"b");if(b!=0 || (a!=0&&a!=25&&a!=50&&a!=100))return "unsupported_lab_payload";
  if(receipts.size()>=64)return "receipt_capacity";
  auto inserted=receipts.emplace(key,NativeReceipt{js(v,"command_id"),hash});auto &receipt=inserted.first->second;
  execution_started=true;std::string reason=submit(lease_generation,ji(v,"expected_revision"),a==50?11:a==25?33:a==100?0:22);
  if(reason!="applied"){receipts.erase(inserted.first);return reason;}
  receipt.revision=current_revision();if(receipt.revision<0)return "execution_unknown";receipt.value=value();receipt.resolved=true;receipt.original=canonical_json(v);std::string state="{\"binding\":"+canonical_json(binding)+",\"input_semantics_hash\":"+quote_json(trusted_input_hash)+",\"result_revision\":"+std::to_string(receipt.revision)+",\"result_value\":"+std::to_string(receipt.value)+"}";receipt.state_hash=native_sha("native-command-state-v0-lab\n"+state);reply_receipt=&receipt;return "executed";
 }catch(const std::exception &){if(current_session)current_session->permit=false;reply_receipt=nullptr;return execution_started?"execution_unknown":"invalid_request";}
}
