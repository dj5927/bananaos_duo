# SPDX-License-Identifier: MIT
cmake_minimum_required(VERSION 3.25)
project(DuoQt6121WaylandSmoke LANGUAGES CXX)
find_package(Qt6 6.12.1 EXACT REQUIRED COMPONENTS
    Core Gui GuiPrivate Widgets WaylandClient Concurrent DBus Multimedia)
qt_standard_project_setup()
qt_add_executable(duo-qt6-wayland-smoke main.cpp)
target_compile_features(duo-qt6-wayland-smoke PRIVATE cxx_std_17)
target_link_libraries(duo-qt6-wayland-smoke PRIVATE Qt6::Core Qt6::Gui Qt6::GuiPrivate
    Qt6::Widgets Qt6::WaylandClient Qt6::Concurrent Qt6::DBus Qt6::Multimedia)
qt_add_resources(duo-qt6-wayland-smoke "payloads" PREFIX "/proof" FILES fixture.txt)
