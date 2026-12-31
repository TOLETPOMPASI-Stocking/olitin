cmake_minimum_required(VERSION 3.16)
project(OlitinStudio LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(PkgConfig REQUIRED)
pkg_check_modules(GTK4 REQUIRED IMPORTED_TARGET gtk4)

add_executable(olitin-studio olitin_studio.cpp)
target_include_directories(olitin-studio PRIVATE ${GTK4_INCLUDE_DIRS})
target_link_libraries(olitin-studio PRIVATE PkgConfig::GTK4)
