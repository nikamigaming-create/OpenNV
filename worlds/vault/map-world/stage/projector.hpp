// A one-way camera monitor for the explicitly requested local simulator.
// No paths, engine pointers, input or save data cross this boundary.
#pragma once
#include <cmath>
#include <cstdio>

class Projector {
    struct Frame {
        volatile LONG serial;
        float at, x, y, z, yaw, pitch, width;
    };
    static_assert(sizeof(Frame) == 32);
    HANDLE mapping = nullptr;
    Frame* frame = nullptr;
public:
    void open() {
        wchar_t value[2]{};
        if (frame || GetEnvironmentVariableW(L"FC_STAGE_CAMERA", value, 2) != 1 || value[0] != L'1'
                || !GetEnvironmentVariableW(L"BVR_XRSIM_DIR", nullptr, 0)) return;
        wchar_t name[64]{};
        swprintf_s(name, L"Local\\FCStageView%lu", GetCurrentProcessId());
        mapping = CreateFileMappingW(INVALID_HANDLE_VALUE, nullptr, PAGE_READWRITE, 0, sizeof(Frame), name);
        if (!mapping || GetLastError() == ERROR_ALREADY_EXISTS) { close(); return; }
        frame = static_cast<Frame*>(MapViewOfFile(mapping, FILE_MAP_WRITE, 0, 0, sizeof(Frame)));
        if (!frame) close();
    }
    void show(const stage::View& view, float t, float shake) {
        if (!frame) return;
        using stage::V;
        const V way = view.to - view.at;
        const V wiggle = V{std::sin(t * 51), std::sin(t * 43 + 1), std::sin(t * 59 + 2)} * (shake * .55f);
        const V point = view.at + wiggle;
        InterlockedIncrement(&frame->serial);
        frame->at = t;
        frame->x = point.x;
        frame->y = point.y;
        frame->z = point.z;
        frame->yaw = -std::atan2(way.x, way.y) * 57.29578f - wiggle.x * .5f;
        frame->pitch = std::atan2(way.z, std::hypot(way.x, way.y)) * 57.29578f - wiggle.z * .5f;
        frame->width = view.wide;
        InterlockedIncrement(&frame->serial);
    }
    void close() {
        if (frame) {
            InterlockedIncrement(&frame->serial);
            frame->at = -1;
            InterlockedIncrement(&frame->serial);
            UnmapViewOfFile(frame);
        }
        if (mapping) CloseHandle(mapping);
        frame = nullptr;
        mapping = nullptr;
    }
};
