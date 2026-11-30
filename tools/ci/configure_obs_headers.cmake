# Configure the official header template for compile-only SDK checks.
# These paths are not a runtime OBS installation configuration.
if(NOT DEFINED SDK_SOURCE OR NOT DEFINED HEADER_OUTPUT)
  message(FATAL_ERROR "SDK_SOURCE and HEADER_OUTPUT required")
endif()
set(OBS_RELEASE_CANDIDATE 0)
set(OBS_BETA 0)
set(OBS_DATA_PATH "data")
set(OBS_PLUGIN_PATH "obs-plugins")
set(OBS_PLUGIN_DESTINATION "obs-plugins")
configure_file("${SDK_SOURCE}/libobs/obsconfig.h.in" "${HEADER_OUTPUT}/obsconfig.h" @ONLY)
