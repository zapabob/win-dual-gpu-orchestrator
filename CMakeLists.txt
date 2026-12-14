cmake_minimum_required(VERSION 3.24)
project(win_dual_gpu_orchestrator VERSION 0.2.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

option(WIN_DUAL_GPU_ENABLE_CUDA "Build live CUDA 2-GPU Pseudo-P2P/SI verification target" ON)

add_library(win_pseudo_p2p_si INTERFACE)
target_include_directories(win_pseudo_p2p_si INTERFACE
    $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
)
target_compile_features(win_pseudo_p2p_si INTERFACE cxx_std_20)

enable_testing()

add_executable(win_pseudo_p2p_si_cpu_test cpp/tests/win_pseudo_p2p_si_test.cpp)
target_link_libraries(win_pseudo_p2p_si_cpu_test PRIVATE win_pseudo_p2p_si)
add_test(NAME win_pseudo_p2p_si_cpu_test COMMAND win_pseudo_p2p_si_cpu_test)

add_executable(sm86_blackwell_compat_test cpp/tests/sm86_blackwell_compat_test.cpp)
target_link_libraries(sm86_blackwell_compat_test PRIVATE win_pseudo_p2p_si)
add_test(NAME sm86_blackwell_compat_test COMMAND sm86_blackwell_compat_test)

if(WIN_DUAL_GPU_ENABLE_CUDA)
    find_package(CUDAToolkit QUIET)
    if(CUDAToolkit_FOUND)
        add_executable(win_pseudo_p2p_si_cuda_test cpp/tests/win_pseudo_p2p_si_test.cpp)
        target_link_libraries(win_pseudo_p2p_si_cuda_test PRIVATE win_pseudo_p2p_si CUDA::cudart)
        target_compile_definitions(win_pseudo_p2p_si_cuda_test PRIVATE STRATA_ENABLE_CUDA_PSEUDO_P2P=1)
        add_test(NAME win_pseudo_p2p_si_cuda_test COMMAND win_pseudo_p2p_si_cuda_test)
    endif()
endif()
