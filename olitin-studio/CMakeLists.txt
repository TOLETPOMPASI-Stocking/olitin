cmake_minimum_required(VERSION 3.16)
project(OlitinStudio VERSION 0.5.6 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(PkgConfig REQUIRED)
pkg_check_modules(GTK4 REQUIRED IMPORTED_TARGET gtk4)

set(STUDIO_SOURCES olitin_studio.cpp)

if(WIN32)
    if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/../assets/olitin.ico")
        list(APPEND STUDIO_SOURCES olitin_studio.rc)
    endif()
    add_executable(olitin-studio WIN32 ${STUDIO_SOURCES})
elseif(APPLE)
    add_executable(olitin-studio ${STUDIO_SOURCES})
else()
    add_executable(olitin-studio ${STUDIO_SOURCES})
endif()

target_include_directories(olitin-studio PRIVATE ${GTK4_INCLUDE_DIRS})
target_link_libraries(olitin-studio PRIVATE PkgConfig::GTK4)

if(MSVC)
    target_compile_options(olitin-studio PRIVATE /utf-8 /W3)
else()
    target_compile_options(olitin-studio PRIVATE -Wall -Wextra)
endif()

# Copy logo next to the built executable automatically
add_custom_command(TARGET olitin-studio POST_BUILD
    COMMAND ${CMAKE_COMMAND} -E copy_if_different
        "${CMAKE_CURRENT_SOURCE_DIR}/olitin_logo.png"
        "$<TARGET_FILE_DIR:olitin-studio>/olitin_logo.png"
    COMMAND ${CMAKE_COMMAND} -E copy_if_different
        "${CMAKE_CURRENT_SOURCE_DIR}/olitin_icon_128.png"
        "$<TARGET_FILE_DIR:olitin-studio>/olitin_icon_128.png"
)
