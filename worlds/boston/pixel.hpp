// Which draws made a pixel. For one frame it reads the chosen pixels before and after every draw and writes down each draw that changed one of them.
// Of a small shape it also keeps the corners and the matrix, so that its outline can be found in the world.
// Only draws into targets as large as the picture count: a mirror or a shadow map has other pixels.
#pragma once
#include <d3d9.h>
#include <cstring>

namespace pixel {
constexpr unsigned kPoints = 8, kTouches = 2048, kOutlines = 64, kCorners = 128;
enum What { Clear = 0, Plain = 1, Indexed = 2 };

struct Touch {
    unsigned point, draw, what, triangles, corners, target, format;     // target: which surface, as a number to compare
    unsigned shader, wide, high;                                        // the pixel shader, and the size of its first texture
    unsigned depth, writes, compare, blend, source, goal;               // the render states that decide whether and how it shows
    unsigned char before[8], after[8];
};
struct Outline { unsigned draw, corners; float matrix[16], at[kCorners][3]; };
struct Question {
    volatile unsigned asked, answered, failed, many, outlines;
    unsigned points, x[kPoints], y[kPoints];
    Touch touches[kTouches];
    Outline shapes[kOutlines];
};

class Watch {
public:
    explicit Watch(Question* q) : question(q) {}
        template <class Call>
    HRESULT around(IDirect3DDevice9* device, What what, unsigned triangles, unsigned corners, unsigned first, Call call) {
        ++draw;
        bool changed = false;
        unsigned char before[kPoints][8], after[kPoints][8];
        D3DSURFACE_DESC target = {};
        IDirect3DSurface9* surface = picture(device, target);
        const bool readable = surface && read(device, surface, target, before);
        const HRESULT result = call();
        if (readable && read(device, surface, target, after))
            for (unsigned p = 0; p < question->points; ++p)
                if (std::memcmp(before[p], after[p], 8)) {
                    note(device, what, triangles, corners, p, surface, target, before[p], after[p]);
                    changed = true;
                }
        if (changed && what == Indexed && corners <= kCorners) keep(device, corners, first);
        if (surface) surface->Release();
        return result;
    }

    // The end of a frame: a question waits for a whole frame, then gets one.
    void turn() {
        if (watching) {
            lost();
            question->answered = question->asked;
        }
        watching = question->asked != question->answered;
        if (watching) question->many = question->outlines = question->failed = draw = 0;
    }
    bool now() const { return watching; }

    void lost() {
        if (strip) strip->Release();
        if (copy) copy->Release();
        strip = copy = nullptr;
    }

private:
    IDirect3DSurface9* picture(IDirect3DDevice9* device, D3DSURFACE_DESC& target) {
        IDirect3DSurface9 *surface = nullptr, *back = nullptr;
        D3DSURFACE_DESC screen = {};
        if (FAILED(device->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &back))) return nullptr;
        back->GetDesc(&screen);
        back->Release();
        if (FAILED(device->GetRenderTarget(0, &surface))) return nullptr;
        surface->GetDesc(&target);
        if (target.Width == screen.Width && target.Height == screen.Height) return surface;
        surface->Release();
        return nullptr;
    }

    bool read(IDirect3DDevice9* device, IDirect3DSurface9* surface, const D3DSURFACE_DESC& target, unsigned char (&out)[kPoints][8]) {
        if (!strip || format != target.Format) {
            lost();
            format = target.Format;
            if (FAILED(device->CreateRenderTarget(kPoints, 1, format, D3DMULTISAMPLE_NONE, 0, FALSE, &strip, nullptr)) ||
                FAILED(device->CreateOffscreenPlainSurface(kPoints, 1, format, D3DPOOL_SYSTEMMEM, &copy, nullptr))) return miss();
        }
        for (unsigned p = 0; p < question->points; ++p) {
            const LONG x = LONG(question->x[p]), y = LONG(question->y[p]);
            const RECT from = {x, y, x + 1, y + 1}, to = {LONG(p), 0, LONG(p) + 1, 1};
            if (FAILED(device->StretchRect(surface, &from, strip, &to, D3DTEXF_NONE))) return miss();
        }
        D3DLOCKED_RECT held;
        if (FAILED(device->GetRenderTargetData(strip, copy)) || FAILED(copy->LockRect(&held, nullptr, D3DLOCK_READONLY))) return miss();
        const unsigned size = format == D3DFMT_A16B16G16R16F || format == D3DFMT_A16B16G16R16 ? 8 : 4;
        std::memset(out, 0, sizeof out);
        for (unsigned p = 0; p < question->points; ++p) std::memcpy(out[p], static_cast<char*>(held.pBits) + p * size, size);
        copy->UnlockRect();
        return true;
    }

    bool miss() {
        question->failed = question->failed + 1;
        lost();
        return false;
    }

    void note(IDirect3DDevice9* device, What what, unsigned triangles, unsigned corners, unsigned p, IDirect3DSurface9* surface,
              const D3DSURFACE_DESC& target, const unsigned char* before, const unsigned char* after) {
        const unsigned at = question->many;
        question->many = at + 1;                                        // goes on counting when the room is used up, so that a loss shows
        if (at >= kTouches) return;
        Touch& t = question->touches[at];
        t = {p, draw, unsigned(what), triangles, corners, unsigned(reinterpret_cast<UINT_PTR>(surface)), unsigned(target.Format)};
        IDirect3DPixelShader9* shader = nullptr;
        if (SUCCEEDED(device->GetPixelShader(&shader)) && shader) {
            t.shader = unsigned(reinterpret_cast<UINT_PTR>(shader));
            shader->Release();
        }
        IDirect3DBaseTexture9* texture = nullptr;
        if (SUCCEEDED(device->GetTexture(0, &texture)) && texture) {
            D3DSURFACE_DESC said = {};
            if (texture->GetType() == D3DRTYPE_TEXTURE) static_cast<IDirect3DTexture9*>(texture)->GetLevelDesc(0, &said);
            t.wide = said.Width, t.high = said.Height;
            texture->Release();
        }
        const struct { D3DRENDERSTATETYPE state; unsigned* place; } states[] = {
            {D3DRS_ZENABLE, &t.depth}, {D3DRS_ZWRITEENABLE, &t.writes}, {D3DRS_ZFUNC, &t.compare},
            {D3DRS_ALPHABLENDENABLE, &t.blend}, {D3DRS_SRCBLEND, &t.source}, {D3DRS_DESTBLEND, &t.goal}};
        for (const auto& s : states) device->GetRenderState(s.state, reinterpret_cast<DWORD*>(s.place));
        std::memcpy(t.before, before, 8);
        std::memcpy(t.after, after, 8);
    }

    void keep(IDirect3DDevice9* device, unsigned corners, unsigned first) {
        const unsigned at = question->outlines;
        question->outlines = at + 1;
        if (at >= kOutlines) return;
        Outline& shape = question->shapes[at];
        shape.draw = draw, shape.corners = 0;
        device->GetVertexShaderConstantF(0, shape.matrix, 4);
        IDirect3DVertexBuffer9* buffer = nullptr;
        UINT offset = 0, stride = 0;
        void* held = nullptr;
        if (FAILED(device->GetStreamSource(0, &buffer, &offset, &stride)) || !buffer) return;
        if (stride >= 12 && SUCCEEDED(buffer->Lock(offset + first * stride, corners * stride, &held, D3DLOCK_READONLY))) {
            for (unsigned c = 0; c < corners; ++c) std::memcpy(shape.at[c], static_cast<char*>(held) + c * stride, 12);
            shape.corners = corners;
            buffer->Unlock();
        }
        buffer->Release();
    }

    Question* question;
    IDirect3DSurface9 *strip = nullptr, *copy = nullptr;
    D3DFORMAT format = D3DFMT_UNKNOWN;
    unsigned draw = 0;
    bool watching = false;
};
}
