// Experimental settings -> update callback -> GPU uniform; no product parameters.
#define GPU_CHAIN_HELPERS_ONLY
#include "gpu_filter_chain_probe.cpp"
#include <rpc.h>
#pragma comment(lib,"rpcrt4.lib")
static std::string server_uuid() { UUID value;RPC_CSTR text=nullptr;need(UuidCreate(&value)==RPC_S_OK,"server_uuid_create");need(UuidToStringA(&value,&text)==RPC_S_OK,"server_uuid_text");std::string result=reinterpret_cast<char *>(text);RpcStringFreeA(&text);return result; }
#define SETTINGS_FUNCTIONS(X)  X(obs_data_create) X(obs_data_release) X(obs_data_set_double) X(obs_data_set_int)  X(obs_data_get_double) X(obs_data_get_int) X(obs_data_set_default_double) X(obs_data_has_user_value)  X(obs_source_update) X(obs_source_reset_settings) X(obs_source_get_settings) X(gs_effect_set_float) X(obs_source_get_uuid) X(obs_data_get_string) X(obs_data_get_obj) X(obs_data_get_bool) X(obs_data_set_string) X(obs_save_source) X(obs_data_save_json) X(obs_data_create_from_json_file) X(obs_data_unset_user_value) X(obs_source_enum_filters) X(obs_source_get_id)
struct PersistentApi : SourceApi {
#define MEMBER(name) decltype(&::name) name=nullptr;
 SETTINGS_FUNCTIONS(MEMBER)
#undef MEMBER
    decltype(&::obs_queue_task) queue;
    decltype(&::obs_get_video_frame_time) frame_time;
    explicit PersistentApi(HMODULE module) : SourceApi(module) {
        queue = reinterpret_cast<decltype(queue)>(GetProcAddress(module,"obs_queue_task"));
        frame_time = reinterpret_cast<decltype(frame_time)>(GetProcAddress(module,"obs_get_video_frame_time"));
        need(queue && frame_time,"persistent_public_api");
#define RESOLVE(name) name=reinterpret_cast<decltype(name)>(GetProcAddress(module,#name)); need(name!=nullptr,#name);
 SETTINGS_FUNCTIONS(RESOLVE)
#undef RESOLVE
    }
};
static PersistentApi *P;
static std::atomic<unsigned> source_creations{0}, filter_creations{0};
static void *create_persistent_input(obs_data_t *settings, obs_source_t *source) { ++source_creations; return create_source(settings,source); }
struct SettingsFilter { obs_source_t *source; float gain=1; long long revision=0; unsigned updates=0; };
static std::vector<SettingsFilter *> settings_filters;
static bool freeze_uniform=false;
static void defaults_filter(obs_data_t *settings) { P->obs_data_set_default_double(settings,"lab_gain",1.0); }
static void update_filter(void *opaque,obs_data_t *settings) {
 auto *data=static_cast<SettingsFilter *>(opaque);
 data->gain=float(P->obs_data_get_double(settings,"lab_gain"));
 data->revision=P->obs_data_get_int(settings,"lab_revision"); ++data->updates;
}
static void *create_persistent_filter(obs_data_t *settings, obs_source_t *source) {
 if(!P->obs_data_get_string(settings,"p4_filter_instance_id")[0]) P->obs_data_set_string(settings,"p4_filter_instance_id",server_uuid().c_str());
 auto *data=new SettingsFilter{source}; update_filter(data,settings);
 settings_filters.push_back(data); ++filter_creations; ++live_objects; return data;
}
static void destroy_settings_filter(void *opaque) { delete static_cast<SettingsFilter *>(opaque); --live_objects; }
static void render_settings_filter(void *opaque,gs_effect_t *) {
 auto *data=static_cast<SettingsFilter *>(opaque); ++C.filter_calls;
 if(!S->obs_source_process_filter_begin_with_color_space(data->source,C.format,C.space,C.direct?OBS_ALLOW_DIRECT_RENDERING:OBS_NO_DIRECT_RENDERING)) { ++C.begin_failures; return; }
 S->gs_blend_state_push(); output_blending();
 P->gs_effect_set_float(S->gs_effect_get_param_by_name(C.filter_effect,"lab_gain"),freeze_uniform?1.0f:data->gain);
 S->obs_source_process_filter_tech_end(data->source,C.filter_effect,C.width,C.height,"IdentityPixels");
 S->gs_blend_state_pop(); ++C.filter_ends;
}
// Read-only resolver: never creates or repairs installation/product identity.
struct BindingScan { unsigned count=0; obs_source_t *target=nullptr; };
static void binding_visit(obs_source_t *,obs_source_t *filter,void *opaque) {
 auto &scan=*static_cast<BindingScan *>(opaque);
 if(!strcmp(P->obs_source_get_id(filter),"p4-gpu-identity-filter")) {++scan.count;scan.target=filter;}
}
static std::string resolve_binding(obs_source_t *source,obs_source_t *expected,obs_data_t *requested,
 const std::string &installation,const std::string &context,const std::string &source_id,const std::string &product,
 const std::string &anchor_path,bool context_available,unsigned &count) {
 auto *anchor=P->obs_data_create_from_json_file(anchor_path.c_str());
 if(!anchor)return "installation_unavailable";
 std::string actual=P->obs_data_get_string(anchor,"installation_id");P->obs_data_release(anchor);
 UUID parsed; if(actual.size()!=36 || UuidFromStringA((RPC_CSTR)actual.c_str(),&parsed)!=RPC_S_OK)return "installation_invalid";
 if(actual!=installation)return "installation_changed";
 if(!context_available)return "context_unavailable";
 BindingScan scan;P->obs_source_enum_filters(source,binding_visit,&scan);count=scan.count;
 if(scan.count!=1)return "filter_count";
 auto *settings=P->obs_source_get_settings(scan.target);
 std::string id=P->obs_data_get_string(settings,"p4_filter_instance_id");P->obs_data_release(settings);
 if(id.size()!=36 || UuidFromStringA((RPC_CSTR)id.c_str(),&parsed)!=RPC_S_OK)return "product_id_missing_or_invalid";
 if(scan.target!=expected || id!=product || source_id!=P->obs_source_get_uuid(source))return "live_identity_changed";
 if(!requested || installation!=P->obs_data_get_string(requested,"installation_id") || context!=P->obs_data_get_string(requested,"obs_context_id") || source_id!=P->obs_data_get_string(requested,"obs_source_uuid") || product!=P->obs_data_get_string(requested,"filter_instance_id"))return "request_binding_mismatch";
 return "exact";
}
static std::atomic<unsigned long long> input_ticks{0}, filter_ticks{0};
static void tick_input(void *, float) { ++input_ticks; }
static void tick_filter(void *, float) { ++filter_ticks; }
struct FrameStep {
    obs_source_t *source;
    std::vector<obs_source_t *> *filters;
    gs_texture_t *texture;
    std::wstring prefix;
    unsigned index;
    bool enabled, frozen, completed=false;
    unsigned wanted_revision=0;
    std::string settings_json;
    uint64_t previous_time, time=0;
    unsigned long long previous_tick=0, input_tick=0, filter_tick=0;
    unsigned calls=0, ends=0, draws=0, direct=0, failures=0;
    std::string error;
};
static void render_step(void *opaque) {
    auto &step=*static_cast<FrameStep *>(opaque);
    step.time=P->frame_time();
    if (step.time<=step.previous_time || input_ticks.load()<=step.previous_tick) return; // Queue may be drained again in the same video iteration.
    for(auto *data:settings_filters) if(data->revision!=step.wanted_revision) return;
    bool entered=false;
    try {
        for (auto *filter:*step.filters) S->obs_source_set_enabled(filter,step.enabled);
        S->obs_enter_graphics(); entered=true;
        C.current=step.texture;
        for(unsigned i=0;i<settings_filters.size();++i) {
            auto *data=settings_filters[i]; auto *settings=P->obs_source_get_settings(data->source);
            char item[320];
            snprintf(item,sizeof(item),"%s{\"gain\":%.9g,\"revision\":%lld,\"updates\":%u,\"settings_gain\":%.9g,\"settings_revision\":%lld,\"gain_user_value\":%s}",i?",":"",double(data->gain),data->revision,data->updates,P->obs_data_get_double(settings,"lab_gain"),P->obs_data_get_int(settings,"lab_revision"),P->obs_data_has_user_value(settings,"lab_gain")?"true":"false");
            P->obs_data_release(settings); step.settings_json+=item;
        }
        C.input_draws=C.filter_calls=C.filter_ends=C.direct_draws=C.begin_failures=0;
        step.input_tick=input_ticks.load(); step.filter_tick=filter_ticks.load();
        capture(step.source,step.prefix+L"-first.bin");
        capture(step.source,step.prefix+L"-repeat.bin");
        step.calls=C.filter_calls; step.ends=C.filter_ends; step.draws=C.input_draws;
        step.direct=C.direct_draws; step.failures=C.begin_failures;
        S->obs_leave_graphics(); entered=false;
        step.completed=true;
    } catch(const std::exception &error) {
        if (entered) S->obs_leave_graphics();
        step.error=error.what(); step.completed=true;
    }
}
int wmain(int argc,wchar_t **argv) {
    // Same 16 args as chain probe, plus deliberately_frozen_binding (negative control).
    if(argc!=19) { fprintf(stderr,"persistent_arguments_required\n"); return 2; }
    bool started=false,entered=false;
    PersistentApi *api=nullptr;
    try {
        C.width = _wtoi(argv[7]); C.height = _wtoi(argv[8]);
        C.format = !wcscmp(argv[9], L"rgba8") ? GS_RGBA : !wcscmp(argv[9], L"bgra8") ? GS_BGRA : GS_RGBA16F;
        need(!wcscmp(argv[9], L"rgba8") || !wcscmp(argv[9], L"bgra8") || !wcscmp(argv[9], L"rgba16f"), "chain_format");
        C.space = C.format == GS_RGBA16F ? GS_CS_SRGB_16F : GS_CS_SRGB;
        C.custom = _wtoi(argv[10]) != 0; C.source_srgb = _wtoi(argv[11]) != 0; C.filter_srgb = _wtoi(argv[12]) != 0;
        C.direct = _wtoi(argv[13]) != 0; C.filters = _wtoi(argv[14]); C.composite = _wtoi(argv[15]) != 0; C.cycles = _wtoi(argv[16]);
        need(C.width && C.width <= 3840 && C.height && C.height <= 2160 && C.filters >= 1 && C.filters <= 2 &&
             (C.cycles == 1 || C.cycles == 3), "chain_lab_profile");
        SetDllDirectoryW(argv[1]);
        HMODULE module = LoadLibraryW((std::wstring(argv[1])+L"/obs.dll").c_str()); need(module != nullptr, "chain_load_obs");
        api = new PersistentApi(module); S = api; P = api;
        need(S->obs_startup("en-US", nullptr, nullptr), "chain_startup"); started = true;
        struct obs_audio_info audio = {};
        audio.samples_per_sec = 48000; audio.speakers = SPEAKERS_STEREO;
        need(S->obs_reset_audio(&audio), "chain_core_audio_thread_init"); // No device/capture modules are loaded.
        std::string data = utf8(argv[2]), backend = utf8((std::wstring(argv[1])+L"/libobs-d3d11.dll").c_str());
        S->obs_add_data_path(data.c_str());
        struct obs_video_info video = {};
        video.graphics_module = backend.c_str(); video.fps_num = 30; video.fps_den = 1;
        video.base_width = video.output_width = 16; video.base_height = video.output_height = 16;
        video.output_format = VIDEO_FORMAT_RGBA; video.adapter = 0; video.colorspace = VIDEO_CS_709;
        video.range = VIDEO_RANGE_FULL; video.gpu_conversion = false;
        need(S->obs_reset_video(&video) == OBS_VIDEO_SUCCESS, "chain_video_init");
        struct obs_source_info source_info = {};
        source_info.id = "p4-gpu-test-input"; source_info.type = OBS_SOURCE_TYPE_INPUT;
        source_info.output_flags = OBS_SOURCE_VIDEO | (C.custom ? OBS_SOURCE_CUSTOM_DRAW : 0) | (C.source_srgb ? OBS_SOURCE_SRGB : 0);
        source_info.get_name = source_name; source_info.create = create_persistent_input; source_info.destroy = destroy_source;
        source_info.get_width = source_width; source_info.get_height = source_height; source_info.video_render = render_input;
        source_info.video_get_color_space = source_space; source_info.video_tick = tick_input;
        S->obs_register_source_s(&source_info, sizeof(source_info));
        struct obs_source_info filter_info = {};
        filter_info.id = "p4-gpu-identity-filter"; filter_info.type = OBS_SOURCE_TYPE_FILTER;
        filter_info.output_flags = OBS_SOURCE_VIDEO | (C.filter_srgb ? OBS_SOURCE_SRGB : 0);
        filter_info.get_name = filter_name; filter_info.create = create_persistent_filter; filter_info.destroy = destroy_settings_filter; filter_info.get_defaults=defaults_filter; filter_info.update=update_filter;
        filter_info.video_tick = tick_filter; filter_info.video_render = render_settings_filter; filter_info.video_get_color_space = source_space;
        S->obs_register_source_s(&filter_info, sizeof(filter_info));
        S->obs_enter_graphics(); entered = true;
        char *error = nullptr;
        C.input_effect = S->gs_effect_create_from_file(utf8((std::wstring(argv[3]).substr(0,std::wstring(argv[3]).find_last_of(L"/\\")+1)+L"gpu_filter_identity.effect").c_str()).c_str(), &error);
        if (error) { fprintf(stderr, "%s\n", error); S->bfree(error); error = nullptr; }
        C.filter_effect = S->gs_effect_create_from_file(utf8(argv[3]).c_str(), &error);
        if (error) { fprintf(stderr, "%s\n", error); S->bfree(error); }
        need(C.input_effect && C.filter_effect, "chain_shader_compile");
        unsigned bpp = C.format == GS_RGBA16F ? 8 : 4;
        auto a = load(argv[4], size_t(C.width)*C.height*bpp), b = load(argv[5], a.size());
        const uint8_t *input_a[] = {a.data()}, *input_b[] = {b.data()};
        gs_texture_t *textures[] = {S->gs_texture_create(C.width, C.height, C.format, 1, input_a, 0),
                                   S->gs_texture_create(C.width, C.height, C.format, 1, input_b, 0)};
        need(textures[0] && textures[1], "chain_upload");
        S->obs_leave_graphics(); entered = false;

        auto *source=S->obs_source_create_private(source_info.id,"Persistent generated input",nullptr);
        need(source!=nullptr,"persistent_source_create");
        std::vector<obs_source_t *> filters;
        for(unsigned i=0;i<C.filters;++i) {
            auto *filter=S->obs_source_create_private(filter_info.id,"Persistent identity filter",nullptr);
            need(filter!=nullptr,"persistent_filter_create");
            S->obs_source_filter_add(source,filter); filters.push_back(filter);
        }

        need(C.filters==1,"gate_lab_single_filter");
        std::string source_id=P->obs_source_get_uuid(source), filter_obs_uuid=P->obs_source_get_uuid(filters[0]);
        auto *identity_settings=P->obs_source_get_settings(filters[0]);std::string filter_id=P->obs_data_get_string(identity_settings,"p4_filter_instance_id");P->obs_data_release(identity_settings);
        need(!filter_id.empty() && filter_id!=filter_obs_uuid,"product_id_is_not_obs_uuid");
        struct OwnerGate { bool armed=false,active=true,available=true,input_confirmed=true;unsigned epoch=1;std::string lease; } owner;
        owner.lease=server_uuid();
        auto *initial_graph=P->obs_save_source(source);need(P->obs_data_save_json(initial_graph,utf8((std::wstring(argv[6])+L"-initial-graph.json").c_str()).c_str()),"identity_fixture_save");P->obs_data_release(initial_graph);
        std::string anchor_path=utf8(argv[18]);
        auto *anchor=P->obs_data_create_from_json_file(anchor_path.c_str());need(anchor!=nullptr,"initial_anchor");
        std::string installation=P->obs_data_get_string(anchor,"installation_id");P->obs_data_release(anchor);
        std::string context=server_uuid(); // Fixture context only; frontend adapter not integrated.
        std::string binding="{\"installation_id\":\""+std::string(installation)+"\",\"obs_context_id\":\""+context+"\",\"obs_source_uuid\":\""+source_id+"\",\"filter_instance_id\":\""+filter_id+"\"}";
        unsigned revision=0, update_calls=0;
        uint64_t previous=0; unsigned long long previous_tick=0;
        std::wstring prefix=argv[6];
        for(unsigned index=0;index<=10;++index) {
            bool applied=false; std::string reason="baseline",status="not_requested";unsigned count=0;
            // Local server fixture only. No request field can execute this grant.
            owner.available=true;owner.input_confirmed=true;
            owner.armed=index>=1 && index<=9;
            owner.active=true;
            bool armed_before=owner.armed;
            obs_source_t *extra=nullptr;
            auto *fixture_settings=P->obs_source_get_settings(filters[0]);
            P->obs_data_set_string(fixture_settings,"p4_filter_instance_id",filter_id.c_str());
            if(index==5 || index==10)P->obs_data_unset_user_value(fixture_settings,"p4_filter_instance_id");
            P->obs_data_release(fixture_settings);
            if(index==6 || index==7) {
                auto *copy=P->obs_data_create();P->obs_data_set_string(copy,"p4_filter_instance_id",index==6?filter_id.c_str():server_uuid().c_str());
                P->obs_data_set_int(copy,"lab_revision",revision);
                extra=S->obs_source_create_private(filter_info.id,"Duplicate fixture",copy);P->obs_data_release(copy);
                need(extra!=nullptr,"duplicate_fixture");S->obs_source_filter_add(source,extra);
            }
            if(index) {
                std::wstring path=prefix+L"-request-"+std::to_wstring(index)+L".json";
                ULONGLONG deadline=GetTickCount64()+20000;
                while(GetFileAttributesW(path.c_str())==INVALID_FILE_ATTRIBUTES && GetTickCount64()<deadline) Sleep(2);
                need(GetFileAttributesW(path.c_str())!=INVALID_FILE_ATTRIBUTES,"gate_mailbox_timeout");
                auto *ticket=P->obs_data_create_from_json_file(utf8(path.c_str()).c_str());need(ticket!=nullptr,"gate_ticket_parse");
                auto *request=P->obs_data_get_obj(ticket,"request");
                auto *identity=request?P->obs_data_get_obj(request,"requested_binding"):nullptr;
                auto *payload=request?P->obs_data_get_obj(request,"payload"):nullptr;
                auto *compat=request?P->obs_data_get_obj(request,"compatibility"):nullptr;
                bool attempt=P->obs_data_get_bool(ticket,"attempt_apply"); reason="observe";
                status=resolve_binding(source,filters[0],identity,installation,context,source_id,filter_id,anchor_path,index!=9,count);
                if(attempt) {
                    bool exact=status=="exact";
                    bool authority=owner.active && owner.lease==P->obs_data_get_string(ticket,"lease_id") && P->obs_data_get_int(ticket,"lease_epoch")==owner.epoch;
                    bool compatible=compat && !strcmp(P->obs_data_get_string(compat,"parameter_schema"),"scratch-product-v0") && !strcmp(P->obs_data_get_string(compat,"algorithm"),"no-render-v0");
                    const char *input=P->obs_data_get_string(request,"input_semantics_hash");
                    long long a=payload?P->obs_data_get_int(payload,"a"):-1,b=payload?P->obs_data_get_int(payload,"b"):-1;
                    if(!authority) reason="lease";
                    else if(!owner.armed) reason="blocked";
                    else if(!owner.available) reason="observation_unavailable";
                    else if(!exact) reason=status;
                    else if(P->obs_data_get_int(request,"expected_revision")!=revision) reason="revision";
                    else if(!owner.input_confirmed || !compatible || strcmp(input,utf8(argv[17]).c_str())) reason="input_or_compatibility";
                    else if(!payload || a<0 || a>100 || b!=0) reason="lab_payload";
                    else {
                        auto *settings=P->obs_data_create();
                        P->obs_data_set_int(settings,"lab_revision",revision+1);P->obs_data_set_double(settings,"lab_gain",double(a)/100);
                        P->obs_source_update(filters[0],settings);P->obs_data_release(settings);++revision;++update_calls;applied=true;reason="applied";
                    }
                }
                if(attempt)owner.armed=false;
                if(compat) P->obs_data_release(compat);if(payload) P->obs_data_release(payload);if(identity) P->obs_data_release(identity);if(request) P->obs_data_release(request);P->obs_data_release(ticket);
            }
            auto *observed_graph=P->obs_save_source(source);
            need(P->obs_data_save_json(observed_graph,utf8((prefix+L"-"+std::to_wstring(index)+L"-binding-graph.json").c_str()).c_str()),"binding_graph_save");P->obs_data_release(observed_graph);
            // Fixture cleanup before pixel oracle; no obs_source_update or identity repair by resolver.
            if(extra) {S->obs_source_filter_remove(source,extra);S->obs_source_release(extra);S->obs_wait_for_destroy_queue();settings_filters.pop_back();}
            FrameStep step{source,&filters,textures[0],prefix+L"-"+std::to_wstring(index),index,true,false};
            step.wanted_revision=revision;step.previous_time=previous;step.previous_tick=previous_tick;
            ULONGLONG deadline=GetTickCount64()+5000;
            while(!step.completed && GetTickCount64()<deadline) { P->queue(OBS_TASK_GRAPHICS,render_step,&step,true);if(!step.completed)Sleep(1); }
            need(step.completed && step.error.empty(),"gate_capture_failed");need(!step.failures && step.calls==step.ends && step.calls>0,"gate_callbacks");
            char oracle[1024];snprintf(oracle,sizeof(oracle),"{\"settings\":[%s],\"revision\":%u,\"update_calls\":%u}\n",step.settings_json.c_str(),revision,update_calls);
            std::wstring oracle_path=prefix+L"-"+std::to_wstring(index)+L"-oracle.json";FILE *audit=_wfopen(oracle_path.c_str(),L"wb");need(audit!=nullptr,"guard_oracle_open");fputs(oracle,audit);need(fclose(audit)==0,"guard_oracle_close");
            std::string visible=owner.available?"["+step.settings_json+"]":"null";
            char record[4096];
            snprintf(record,sizeof(record),"{\"index\":%u,\"pid\":%lu,\"applied\":%s,\"reason\":\"%s\",\"revision\":%u,\"update_calls\":%u,\"frame_time\":%llu,\"input_ticks\":%llu,\"filter_ticks\":%llu,\"settings\":%s,\"binding\":%s,\"lease_id\":\"%s\",\"lease_epoch\":%u,\"gate_before\":\"%s\",\"gate_after\":\"%s\",\"observation_available\":%s,\"obs_filter_uuid\":\"%s\",\"resolver_status\":\"%s\",\"product_filter_count\":%u}\n",index,GetCurrentProcessId(),applied?"true":"false",reason.c_str(),revision,update_calls,step.time,step.input_tick,step.filter_tick,visible.c_str(),binding.c_str(),owner.lease.c_str(),owner.epoch,armed_before?"lab_armed":"blocked",owner.armed?"lab_armed":"blocked",owner.available?"true":"false",filter_obs_uuid.c_str(),status.c_str(),count);
            std::wstring response=prefix+(index?L"-response-"+std::to_wstring(index):L"-hello")+L".json";
            FILE *output=_wfopen((response+L".tmp").c_str(),L"wb");need(output!=nullptr,"gate_response_open");fputs(record,output);need(fclose(output)==0,"gate_response_close");need(MoveFileW((response+L".tmp").c_str(),response.c_str()),"gate_response_publish");
            previous=step.time;previous_tick=step.input_tick;
        }
        auto *final_graph=P->obs_save_source(source);need(P->obs_data_save_json(final_graph,utf8((std::wstring(argv[6])+L"-final-graph.json").c_str()).c_str()),"final_fixture_save");P->obs_data_release(final_graph);
        for(auto *filter:filters) { S->obs_source_filter_remove(source,filter); S->obs_source_release(filter); }
        S->obs_source_release(source); S->obs_wait_for_destroy_queue();
        need(live_objects.load()==0,"persistent_objects_not_destroyed");
        S->obs_enter_graphics(); entered=true;
        for(auto *texture:textures) S->gs_texture_destroy(texture);
        S->gs_effect_destroy(C.input_effect); S->gs_effect_destroy(C.filter_effect);
        S->obs_leave_graphics(); entered=false;
        std::string runtime=S->obs_get_version_string();
        S->obs_shutdown(); started=false;
        printf("{\"runtime\":"); quoted(runtime.c_str());
        printf(",\"source_creations\":%u,\"filter_creations\":%u,\"destroyed_all\":true,\"update_calls\":%u}\n",source_creations.load(),filter_creations.load(),update_calls);
        delete api; S=nullptr; P=nullptr; return 0;
    } catch(const std::exception &error) {
        fprintf(stderr,"persistent_failed: %s\n",error.what());
        if(S && entered) S->obs_leave_graphics();
        if(S && started) S->obs_shutdown();
        delete api; S=nullptr; P=nullptr; return 1;
    }
}
