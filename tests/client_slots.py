"""Run python tests/client_slots.py with a C++17 compiler. Uses the actual hook bodies."""
from pathlib import Path
import os
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
src=(root / "utils.cpp").read_text(encoding="utf-8")
hdr=(root / "utils.h").read_text(encoding="utf-8")
def extract(text, start):
    i=text.index(start)
    return text[i:text.index("\n}",i)+2]
cpp=r'''
#include <cassert>
#include <string>
using uint64=unsigned long long;
struct CPlayerSlot { int v; int Get(){return v;} };
struct CSteamID { uint64 id; CSteamID(uint64 v):id(v){} uint64 ConvertToUint64() const{return id;} };
using CBufferString=int;
using ENetworkDisconnectionReason=int;
struct Menus {
 void Hook_OnClientConnected(CPlayerSlot,const char*,uint64,const char*,const char*,bool);
 bool Hook_ClientConnect(CPlayerSlot,const char*,uint64,const char*,bool,CBufferString*);
 void Hook_ClientPutInServer(CPlayerSlot,const char*,int,uint64);
 void OnClientDisconnect(CPlayerSlot,ENetworkDisconnectionReason,const char*,uint64,const char*);
};
struct Core { void ClosePlayerMenu(int i){assert(i>=0 && i<64);} } core;
auto g_pMenusCore=&core;
std::string g_MenuPlayer[64],g_TextMenuPlayer[64]; int g_iMenuItem[64];
'''
cpp+=extract(hdr,'class Player\n{')+';\nPlayer* m_Players[64];\n'
for fn in ['static bool IsTrackedSlot(', 'void Menus::Hook_OnClientConnected(', 'bool Menus::Hook_ClientConnect(', 'void Menus::Hook_ClientPutInServer(', 'void Menus::OnClientDisconnect(']:
    cpp+=extract(src,fn)+'\n'
cpp+=r'''
int main(){
 Menus menus;
 for (int i: {-1,64,1000,0,1,63}) {
    CPlayerSlot slot{i};
    auto put=[&](uint64 uid){menus.Hook_ClientPutInServer(slot,"",0,uid);};
    auto drop=[&](uint64 uid){menus.OnClientDisconnect(slot,0,"",uid,"");};
    put(0); drop(0);
    menus.Hook_OnClientConnected(slot,"",0,"","",true);
    put(0);
    if(i>=0 && i<64)assert(m_Players[i]->IsInGame() && m_Players[i]->IsFakeClient());
    drop(0);put(0);drop(0);
    menus.Hook_ClientConnect(slot,"",799,nullptr,false,nullptr);
    if(i<0||i>=64)continue;
    auto id=m_Players[i]->GetUnauthenticatedSteamId();
    put(798);assert(!m_Players[i]->IsInGame());
    put(799);assert(m_Players[i]->IsInGame());
    drop(799);delete id;put(799);assert(!m_Players[i]);
 }
}
'''
with tempfile.TemporaryDirectory() as work:
    source = Path(work) / "slots.cpp"
    source.write_text(cpp, encoding="utf-8")
    if os.name == "nt":
        command = ["cl", "/nologo", "/std:c++17", "/EHsc", "slots.cpp"]
        binary = "slots.exe"
    else:
        command = [os.getenv("CXX", "c++"), "-std=c++17", "-g",
                   "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
                   "-no-pie", "slots.cpp", "-o", "slots"]
        binary = "slots"
    subprocess.run(command, cwd=work, check=True)
    subprocess.run([str(Path(work) / binary)], cwd=work, check=True)
    print("Client slot lifecycle passed")
