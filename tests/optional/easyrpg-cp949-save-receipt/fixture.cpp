#include <lcf/lmu/reader.h>
#include <lcf/lsd/reader.h>
#include <lcf/rpg/map.h>
#include <lcf/rpg/save.h>
#include <iostream>
#include <string>
int main(int n,char** argv) {
 if(n==3 && std::string(argv[1])=="inspect") {auto a=lcf::LSD_Reader::Load(argv[2],"949"); if(!a)return 3; for(auto const& actor:a->actors) std::cout<<actor.name<<'\n'; return 0; }
 if(n!=6)return 2;
 auto m=lcf::LMU_Reader::Load(argv[1],"1252"); if(!m)return 3;
 m->events.clear(); lcf::rpg::Event e; e.ID=1; e.name="Synthetic acceptance"; e.x=2; e.y=2;
 lcf::rpg::EventPage p; p.ID=1; p.trigger=lcf::rpg::EventPage::Trigger_auto_start;
 auto add=[&](int code,const char* text,std::initializer_list<int32_t> args){lcf::rpg::EventCommand c;c.code=code;c.string=lcf::DBString(std::string_view(text));c.parameters=args;p.event_commands.push_back(c);};
 add(10610,argv[3],{1}); if(std::string(argv[5])=="save")add(11910,"",{}); else add(11110,argv[4],{1,0,160,120,0,100,0,0,100,100,100,100,0,0}); 
 e.pages.push_back(p);m->events.push_back(e);return lcf::LMU_Reader::Save(argv[2],*m,lcf::EngineVersion::e2k3,"949")?0:4;
}
