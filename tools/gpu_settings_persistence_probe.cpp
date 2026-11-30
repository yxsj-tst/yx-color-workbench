// Experimental settings -> update callback -> GPU uniform; no product parameters.
#define GPU_CHAIN_HELPERS_ONLY
#include "gpu_filter_chain_probe.cpp"
#define SETTINGS_FUNCTIONS(X)  X(obs_data_create) X(obs_data_release) X(obs_data_set_double) X(obs_data_set_int)  X(obs_data_get_double) X(obs_data_get_int) X(obs_data_set_default_double) X(obs_data_has_user_value)  X(obs_source_update) X(obs_source_reset_settings) X(obs_source_get_settings) X(gs_effect_set_float) X(obs_save_source) X(obs_load_private_source) X(obs_data_save_json) X(obs_data_create_from_json_file) X(obs_source_get_ref) X(obs_source_enabled)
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
static bool restore_mode=false;
static void defaults_filter(obs_data_t *settings) { P->obs_data_set_default_double(settings,"lab_gain",1.0); }
static void update_filter(void *opaque,obs_data_t *settings) {
 auto *data=static_cast<SettingsFilter *>(opaque);
 data->gain=float(P->obs_data_get_double(settings,"lab_gain"));
 data->revision=P->obs_data_get_int(settings,"lab_revision"); ++data->updates;
}
static void *create_persistent_filter(obs_data_t *settings, obs_source_t *source) {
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
        if(!restore_mode) for (auto *filter:*step.filters) S->obs_source_set_enabled(filter,step.enabled);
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
    if(argc!=20) { fprintf(stderr,"persistent_arguments_required\n"); return 2; }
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

        restore_mode=!wcscmp(argv[18],L"load");
        need(restore_mode || !wcscmp(argv[18],L"save"),"persistence_mode");
        unsigned target=_wtoi(argv[17]); need(target<10,"persistence_target");
        obs_source_t *source=nullptr;
        if(restore_mode) {
            auto *saved=P->obs_data_create_from_json_file(utf8(argv[19]).c_str()); need(saved!=nullptr,"snapshot_parse");
            source=P->obs_load_private_source(saved); P->obs_data_release(saved);
        } else source=S->obs_source_create_private(source_info.id,"Persistent generated input",nullptr);
        need(source!=nullptr,"persistent_source_create");
        std::vector<obs_source_t *> filters;
        if(restore_mode) {
            need(settings_filters.size()==C.filters,"loaded_filter_count");
            for(auto *data:settings_filters) filters.push_back(P->obs_source_get_ref(data->source));
        } else for(unsigned i=0;i<C.filters;++i) {
            auto *filter=S->obs_source_create_private(filter_info.id,"Persistent identity filter",nullptr);
            need(filter!=nullptr,"persistent_filter_create");
            S->obs_source_filter_add(source,filter); filters.push_back(filter);
        }
        const bool enabled[]={true,true,true,true,false,false,true,true,true,true};
        const float gain0[]={1,.5f,.25f,1,.5f,.25f,.25f,1,0,1};
        const float gain1[]={1,1,.5f,.25f,1,.5f,.5f,1,.5f,1};
        freeze_uniform=false;
        uint64_t previous=0;
        unsigned long long previous_tick=0;
        std::string frames;
        for(unsigned index=restore_mode?target:0;index<=target;++index) {
            if(index && !restore_mode) for(unsigned f=0;f<filters.size();++f) {
                auto *settings=P->obs_data_create();
                P->obs_data_set_int(settings,"lab_revision",index);
                if(index!=7) P->obs_data_set_double(settings,"lab_gain",f?gain1[index]:gain0[index]);
                if(index==7) P->obs_source_reset_settings(filters[f],settings);
                else P->obs_source_update(filters[f],settings);
                P->obs_data_release(settings);
            }
            FrameStep step{source,&filters,textures[0],std::wstring(argv[6])+L"-"+std::to_wstring(index),index,restore_mode?P->obs_source_enabled(filters[0]):enabled[index],false};
            step.wanted_revision=index; step.previous_time=previous; step.previous_tick=previous_tick;
            ULONGLONG deadline=GetTickCount64()+5000;
            while(!step.completed && GetTickCount64()<deadline) { P->queue(OBS_TASK_GRAPHICS,render_step,&step,true); if(!step.completed) Sleep(1); }
            need(step.completed,"persistent_frame_timeout");
            need(step.error.empty(),step.error.c_str());
            need(step.time>previous && step.input_tick>previous_tick,"persistent_tick_not_advanced");
            need(live_objects.load()==C.filters+1,"persistent_graph_recreated_or_missing");
            need(!step.failures && (step.enabled ? step.calls>=C.filters && step.calls==step.ends && step.draws>0 : step.calls==0 && step.draws>0),"persistent_callback_path");
            char record[2048];
            snprintf(record,sizeof(record),"%s{\"index\":%u,\"enabled\":%s,\"frame_time\":%llu,\"input_ticks\":%llu,\"filter_ticks\":%llu,\"filter_calls\":%u,\"filter_ends\":%u,\"source_draws\":%u,\"direct_draws\":%u,\"live_objects\":%u,\"settings\":[%s]}",frames.empty()?"":",",index,step.enabled?"true":"false",step.time,step.input_tick,step.filter_tick,step.calls,step.ends,step.draws,step.direct,live_objects.load(),step.settings_json.c_str());
            frames+=record; previous=step.time; previous_tick=step.input_tick;
        }
        auto *snapshot=P->obs_save_source(source); need(snapshot!=nullptr,"save_graph");
        std::string destination=restore_mode?utf8((std::wstring(argv[6])+L"-roundtrip.json").c_str()):utf8(argv[19]);
        need(P->obs_data_save_json(snapshot,destination.c_str()),"save_graph_file"); P->obs_data_release(snapshot);
        if(restore_mode && !P->obs_source_enabled(filters[0])) {
            for(auto *filter:filters) S->obs_source_set_enabled(filter,true);
            FrameStep step{source,&filters,textures[0],std::wstring(argv[6])+L"-reenabled",target,true,false};
            step.wanted_revision=target; step.previous_time=previous; step.previous_tick=previous_tick;
            ULONGLONG deadline=GetTickCount64()+5000;
            while(!step.completed && GetTickCount64()<deadline) { P->queue(OBS_TASK_GRAPHICS,render_step,&step,true); if(!step.completed) Sleep(1); }
            need(step.completed && step.error.empty(),"load_reenable_failed");
            need(step.calls>=C.filters && step.calls==step.ends && !step.failures,"load_reenable_callbacks");
            char record[2048];
            snprintf(record,sizeof(record),",{\"index\":%u,\"reenabled\":true,\"enabled\":true,\"frame_time\":%llu,\"input_ticks\":%llu,\"filter_ticks\":%llu,\"filter_calls\":%u,\"filter_ends\":%u,\"source_draws\":%u,\"direct_draws\":%u,\"live_objects\":%u,\"settings\":[%s]}",target,step.time,step.input_tick,step.filter_tick,step.calls,step.ends,step.draws,step.direct,live_objects.load(),step.settings_json.c_str());
            frames+=record;
        }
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
        printf(",\"pid\":%lu,\"loaded\":%s,\"parameter_commands\":%u,\"source_creations\":%u,\"filter_creations\":%u,\"destroyed_all\":true,\"frames\":[%s]}\n",GetCurrentProcessId(),restore_mode?"true":"false",restore_mode?0:target,source_creations.load(),filter_creations.load(),frames.c_str());
        delete api; S=nullptr; P=nullptr; return 0;
    } catch(const std::exception &error) {
        fprintf(stderr,"persistent_failed: %s\n",error.what());
        if(S && entered) S->obs_leave_graphics();
        if(S && started) S->obs_shutdown();
        delete api; S=nullptr; P=nullptr; return 1;
    }
}
