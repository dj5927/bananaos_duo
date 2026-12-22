# SPDX-License-Identifier: MIT
cmake_minimum_required(VERSION 3.22)
project(duo_azahar_rf_qt_preflight LANGUAGES CXX)

find_package(Qt6 REQUIRED COMPONENTS Core Gui Widgets Multimedia Concurrent DBus)
qt_add_executable(duo-azahar-rf-qt-preflight main.cpp)
target_compile_features(duo-azahar-rf-qt-preflight PRIVATE cxx_std_17)
target_link_libraries(duo-azahar-rf-qt-preflight PRIVATE
    Qt6::Core Qt6::Gui Qt6::Widgets Qt6::Multimedia Qt6::Concurrent Qt6::DBus)
# Match the private QPA header lookup used by the pinned Azahar RF.
if(Qt6_VERSION VERSION_GREATER_EQUAL "6.10")
    set(QT_NO_PRIVATE_MODULE_WARNING ON)
    find_package(Qt6 REQUIRED COMPONENTS GuiPrivate)
    target_link_libraries(duo-azahar-rf-qt-preflight PRIVATE Qt6::GuiPrivate)
else()
    target_include_directories(duo-azahar-rf-qt-preflight PRIVATE ${Qt6Gui_PRIVATE_INCLUDE_DIRS})
endif()
find_path(DUO_VULKAN_HEADERS vulkan/vulkan.h REQUIRED)
target_include_directories(duo-azahar-rf-qt-preflight PRIVATE "${DUO_VULKAN_HEADERS}")
target_link_libraries(duo-azahar-rf-qt-preflight PRIVATE ${CMAKE_DL_LIBS})
