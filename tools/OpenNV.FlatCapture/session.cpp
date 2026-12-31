// Optional xNVSE diagnostic companion. No install in the owned Data directory.
// Only public interfaces. Built for the x86 1.4.0.525 runtime. The display
// works independently. With no session environment this plugin is inert.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <cstdio>
#include <cstring>
#include <cmath>
#include <cstdint>
#include <string>
#include <share.h>
#include <cstddef>
#include "frame_sink.hpp"
#pragma comment(lib,"user32.lib")
namespace {
using Word=uint32_t;
struct Api {
    Word nvse,runtime,editorVersion,editor;
    void* reg;void* base;
    void* (__cdecl* get)(Word);
    Word (__cdecl* handle)();
};
struct Info {Word version;const char* name;Word release;};
struct Message {const char* from;Word type,size;void* data;};
struct Messages {Word version;bool (__cdecl* listen)(Word,const char*,void(__cdecl*)(Message*));};
struct Console {Word version;bool (__cdecl* run)(const char*,void*);};
struct Script;
struct alignas(8) Result {union{double number;void* object;} data{};unsigned char type=0;};
struct Expressions {
    bool (__cdecl* evaluate)(Script*,void*,void*,Result*,unsigned char,...);
    void *params,*extract,*format,*callAlt,*compile;
    Script* (__cdecl* make)(const char*);
};
static_assert(sizeof(Result)==16&&offsetof(Result,type)==8);
Console* console;
Expressions* expressions;
Script *mainMenu,*menu,*inScene,*x,*y,*z,*yaw,*pitch,*clockHour,*ttw,*dialogue,*motion;
std::wstring path;
FILE* report;
ULONGLONG last,requested,started;
unsigned lastId=0,active=0;
bool stop=false,ready=false;
Script* expression(const char* src){return expressions->make(src);}
double value(Script* s){
    Result out;
    if(!s||!expressions->evaluate(s,nullptr,nullptr,&out,0)||out.type!=1||!std::isfinite(out.data.number))return -1.;
    return out.data.number;
}
void write(const char* event,unsigned id){
    const auto t=GetTickCount64()-started;
    fprintf(report,"%llu %s %u",t,event,id);
    if(ready){
        const auto main=value(mainMenu);
        const auto ui=value(menu);
        fprintf(report," main=%.0f ui=%.0f ttw=%.0f",main,ui,value(ttw));
        if(main==0.)fprintf(report," dialogue=%.0f x=%.3f y=%.3f z=%.3f yaw=%.3f pitch=%.3f hour=%.5f runningFlag=%.0f",
                 value(dialogue),value(x),value(y),value(z),value(yaw),value(pitch),value(clockHour),value(motion));
    }
    fputc('\n',report);
    fflush(report);
}
void fail(const char* reason){stop=true;write(reason,active);}
bool editorId(const char* id){
    if(!id[0]||(id[0]<'A'||id[0]>'Z')&&(id[0]<'a'||id[0]>'z'))return false;
    return strlen(id)<=73&&strspn(id,"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_")==strlen(id);
}
void tick(){
    const auto t=GetTickCount64();
    if(t-last<100)return;
    last=t;
    if(active){
        if(t-requested>60000){fail("transfer_timeout");return;}
        if(t-requested<900||value(menu)!=0.||value(mainMenu)!=0.)return;
        if(inScene&&value(inScene)!=1.)return;
        write("done",active);active=0;inScene=nullptr;
        return;
    }
    FILE* src=_wfsopen((path+L"\\step.txt").c_str(),L"rb",_SH_DENYNO);
    if(!src)return;
    char row[180]{};
    auto length=fread(row,1,sizeof(row)-1,src);
    bool complete=feof(src)!=0;
    fclose(src);
    if(!length||!complete||strlen(row)!=length)return;
    unsigned id=0;
    char op[12]{},form[74]{},tail=0;
    int count=0;
    if(sscanf_s(row,"%u %11[a-z]",&id,op,static_cast<unsigned>(sizeof(op)))!=2||id<=lastId)return;
    const auto header=std::to_string(id)+" "+op;
    if(strncmp(row,header.c_str(),header.size())){fail("bad_header");return;}
    count=static_cast<int>(header.size());
    if(id!=lastId+1){fail("out_of_order");return;}
    lastId=id;active=id;requested=t;
    const char* detail=row+count;
    if(!strcmp(op,"status")&&!*detail){write("done",id);active=0;return;}
    if(!strcmp(op,"finish")&&!*detail){write("done",id);stop=true;return;}
    if(value(mainMenu)!=1.&&value(menu)!=0.){fail("menu_busy");return;}
    if(!strcmp(op,"look")){
        double a=0.,b=0.;
        if(value(mainMenu)!=0.||sscanf_s(detail," %lf %lf%c",&a,&b,&tail,1u)!=2||!(a>=0&&a<=360&&b>=-85&&b<=85)){fail("bad_look");return;}
        char buffer[64]{};
        sprintf_s(buffer,"Player.SetAngle Z %.4f",a);
        console->run(buffer,nullptr);
        sprintf_s(buffer,"Player.SetAngle X %.4f",b);
        console->run(buffer,nullptr);
        return;
    }
    char cmd[120]{},check[140]{};
    if(!strcmp(op,"cell")){
        if(sscanf_s(detail," %73s%c",form,74u,&tail,1u)!=1||!editorId(form)){fail("bad_cell");return;}
        sprintf_s(cmd,"coc %s",form);
        sprintf_s(check,"Player.GetInCell %s",form);
    } else if(!strcmp(op,"world")){
        int cx=0,cy=0;
        if(sscanf_s(detail," %73s %d %d%c",form,74u,&cx,&cy,&tail,1u)!=3||!editorId(form)||
           cx< -999||cx>999||cy< -999||cy>999){fail("bad_world");return;}
        sprintf_s(cmd,"cow %s %d %d",form,cx,cy);
        sprintf_s(check,"Player.GetInWorldspace %s",form);
    } else {fail("bad_step");return;}
    inScene=expression(check);
    if(!inScene){fail("unknown_destination");return;}
    write("request",id);
    console->run(cmd,nullptr);
}
void receive(Message* message){
    if(!report||!message||stop)return;
    switch(message->type){
    case 1:case 2:case 7:fail("exit");fclose(report);report=nullptr;return;
    case 3:case 4:case 6:fail("save_or_load");return;
    case 18:
        mainMenu=expression("MenuMode 4");menu=expression("MenuMode");
        dialogue=expression("MenuMode 1009");
        ttw=expression("IsModLoaded \"TaleOfTwoWastelands.esm\"");
        x=expression("Player.GetPos X");y=expression("Player.GetPos Y");z=expression("Player.GetPos Z");
        yaw=expression("Player.GetAngle Z");pitch=expression("Player.GetAngle X");
        clockHour=expression("GameHour");motion=expression("Player.IsRunning");
        if(!mainMenu||!menu||!dialogue||!ttw||!x||!y||!z||!yaw||!pitch||!clockHour){fail("unavailable");return;}
        ready=true;write("ready",0);return;
    case 20:if(ready)tick();return;
    }
}
}
extern "C" __declspec(dllexport) bool __cdecl NVSEPlugin_Query(const Api* api,Info* info){
    info->version=1;info->name="OpenNVPrivateSession";info->release=1;
    return !api->editor&&api->runtime==0x040020D0;
}
extern "C" __declspec(dllexport) bool __cdecl NVSEPlugin_Load(const Api* api){
    wchar_t folder[MAX_PATH]{};
    const auto length=GetEnvironmentVariableW(L"FC_PRIVATE_SESSION",folder,MAX_PATH);
    if(!length)return true;
    std::wstring desktop;
    if(length>=MAX_PATH-19||!projection::privateDesktop(desktop))return false;
    path=folder;
    if(path.size()<desktop.size()||path.substr(path.size()-desktop.size())!=desktop)return false;
    report=_wfsopen((path+L"\\runtime.log").c_str(),L"w",_SH_DENYNO);
    if(!report)return false;
    started=GetTickCount64();
    write("pid",GetCurrentProcessId());
    auto messaging=static_cast<Messages*>(api->get(2));
    console=static_cast<Console*>(api->get(1));
    expressions=static_cast<Expressions*>(api->get(6));
    return messaging&&console&&expressions&&messaging->listen(api->handle(),"NVSE",receive);
}
