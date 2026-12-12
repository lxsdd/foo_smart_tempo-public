#include "rhythm_fusion.hpp"
#include <iostream>
using namespace smart_tempo::rhythm_r5c;
unsigned count=0;
void check(bool x,const char* name){if(!x)throw std::runtime_error(name);++count;std::cout<<"PASS "<<name<<'\n';}
template<class F> void reject(F f,const char* name){bool yes=false;try{f();}catch(const std::invalid_argument&){yes=true;}check(yes,name);}
int main(){try{
 constexpr unsigned rate=16000;
 Member a{0,{1,2},120,.9,true,{8000,16000,24000,32000}},b=a;b.id={8193,2};b.view=1;
 check(aligned(a,b,rate),"same pulse distinct sources align");for(auto& x:b.matched)x+=4000;check(!aligned(a,b,rate),"same BPM opposite phase remains separate");b=a;b.bpm=240;check(!aligned(a,b,rate),"harmonic is not identical family");
 Pulse p{};p.bpm=120;p.matched={8000,16000,24000,32000};check(repeated(p,{0,40000},rate),"sustained pulse across halves");check(!repeated(p,{0,160000},rate),"local fill not global pulse");
 Extractor ex(rate,1);std::vector<float> pcm(rate*12);for(std::size_t i=3200;i<pcm.size();i+=rate/2)for(unsigned j=0;j<120&&i+j<pcm.size();++j)pcm[i+j]=float(.5*std::exp(-double(j)/40)*std::sin(2*pi*730*j/rate));ex.push(0,pcm.data(),pcm.size());auto raw=ex.finish();auto rob=suppress_background(raw);std::vector<View> views;for(unsigned i=0;i<8;++i)views.push_back(analyze_view(i<4?rob.features:raw,i));
 // Long exact grids force the shared matcher to poll inside the scan.
 struct Cancelled{};
 Member long_a{0,{1,2},120,.9,true,{}},long_b=long_a;
 for(Frame i=0;i<4096;++i)long_a.matched.push_back(i*8000);
 long_b.matched=long_a.matched;unsigned calls=0;
 check(matching(long_a.matched,long_b.matched,0,[&]{++calls;})==4096&&calls==18,"exact long matcher count and polling");
 check(aligned(long_a,long_b,rate),"long exact family unchanged");
 const auto saved=long_a.matched;
 for(unsigned at:{1u,2u,9u,18u}){unsigned seen=0;bool stopped=false;try{(void)aligned(long_a,long_b,rate,[&]{if(++seen==at)throw Cancelled{};});}catch(const Cancelled&){stopped=true;}
 check(stopped&&seen==at&&long_a.matched==saved&&long_b.matched==saved,"phase match cancellation leaves source grids unchanged");}
 auto f=fuse(views,rate);check(f.source&&f.bpm>119.9&&f.bpm<120.1&&f.status==Track::Status::stable,"decoded PCM stable pulse");validate_fusion(f,views,rate);check(f.reason=="base_unchanged","base preserved");check(!f.families.empty(),"family ledger available");
 calls=0;auto checked=fuse(views,rate,[&]{++calls;});validate_fusion(checked,views,rate);check(calls>20&&checked.source==f.source&&checked.bpm==f.bpm&&checked.reason==f.reason,"checkpointed fusion retains exact decision");
 unsigned seen=0;bool stopped=false;try{(void)fuse(views,rate,[&]{if(++seen==calls)throw Cancelled{};});}catch(const Cancelled&){stopped=true;}check(stopped&&seen==calls,"fusion final return boundary cancellable");
 calls=0;validate_fusion(f,views,rate,[&]{++calls;});seen=0;stopped=false;try{validate_fusion(f,views,rate,[&]{if(++seen==calls)throw Cancelled{};});}catch(const Cancelled&){stopped=true;}check(stopped&&seen==calls,"fusion replay final boundary cancellable");validate_fusion(f,views,rate);
 // Same original evidence reused across family, relation and metric consumers.
 GlobalMeasurements shared(views,rate);
 auto reused=fuse(views,rate,{},&shared);validate_fusion(reused,views,rate);
 std::size_t global_count=0;for(const auto& v:views)global_count+=v.global.pulses.size();
 check(shared.computed()==global_count&&shared.hits()>0,"each global candidate measured once in fusion and reused by relation queries");
 const auto& original=views[0].global.pulses.front();
 auto direct=measure(original,views[0].global.onsets[0],views[0].global.observations[0].decoded,rate);
 const auto before=shared.computed(),hits=shared.hits();
 auto cached=shared.board(0).get(original);
 check(same_evidence(direct,cached)&&shared.computed()==before&&shared.hits()==hits+1,"all five original evidence fields exact on cache hit");
 auto copy=original;
 reject([&]{(void)shared.board(0).get(copy);},"equal ID and BPM copy is not original source object");
 reject([&]{(void)shared.board(4).get(original);},"foreign view object not admitted");
 reject([&]{(void)fuse(views,rate+1,{},&shared);},"wrong clock cannot reuse evidence context");
 auto foreign=views;
 reject([&]{(void)fuse(foreign,rate,{},&shared);},"other capture cannot reuse evidence context");
 reject([&]{(void)relations(views[4].global,0,rate,{},&shared.board(0));},"relation scope cannot borrow other board");
 BoardMeasurements fresh(views[0].global,0,rate);
 stopped=false;try{(void)fresh.get(original,[]{throw Cancelled{};});}catch(const Cancelled&){stopped=true;}
 check(stopped&&fresh.computed()==0&&fresh.hits()==0,"cancelled first measurement publishes no value");
 check(same_evidence(fresh.get(original),direct)&&fresh.computed()==1,"fresh context computes exact original evidence");
 stopped=false;try{(void)fresh.get(original,[]{throw Cancelled{};});}catch(const Cancelled&){stopped=true;}
 check(stopped&&fresh.hits()==0&&fresh.computed()==1,"cached lookup remains cancellable");
 auto alt=selected(views[4]);check(alt&&alt->bpm==f.bpm&&!(alt->id==*f.source),"same BPM independent source mutation fixture");auto bad=f;bad.source=alt->id;reject([&]{validate_fusion(bad,views,rate);},"reject same BPM swapped source");
 bad=f;bad.view=4;reject([&]{validate_fusion(bad,views,rate);},"reject view substitution");bad=f;bad.bpm+=.001;reject([&]{validate_fusion(bad,views,rate);},"reject synthetic BPM change");bad=f;bad.families[0].members[0].score-=.01;reject([&]{validate_fusion(bad,views,rate);},"reject fabricated score");bad=f;bad.families[0].anchor.matched[0]++;reject([&]{validate_fusion(bad,views,rate);},"reject changed phase witness");bad=f;bad.families[0].members.push_back(bad.families[0].members[0]);reject([&]{validate_fusion(bad,views,rate);},"reject duplicate family member");bad=f;bad.families.clear();reject([&]{validate_fusion(bad,views,rate);},"reject missing ledger");bad=f;bad.decision_witnesses.push_back(*f.source);reject([&]{validate_fusion(bad,views,rate);},"reject invented decision witness");
 // C++17 optional equality uses the exact witness fields, including absence.
 const std::optional<SpectralCoverConflict> empty, witness=SpectralCoverConflict{0,{1,2},{32769,2},{32769,3},{32769,4}};
 auto changed=witness;
 check(empty==std::optional<SpectralCoverConflict>{}&&witness==changed&&!(empty==witness)&&!(witness==empty),"optional witness equality and presence");
 changed->proposed_view=3;check(!(witness==changed),"spectral witness view identity");
 changed=witness;changed->proposed_source.serial++;check(!(witness==changed),"spectral witness proposed source identity");
 changed=witness;changed->a.serial++;check(!(witness==changed),"spectral witness first pulse identity");
 changed=witness;changed->b.serial++;check(!(witness==changed),"spectral witness second pulse identity");
 changed=witness;changed->covering.serial++;check(!(witness==changed),"spectral witness covering source identity");
 bad=f;bad.spectral_cover_conflict=SpectralCoverConflict{0,*f.source,*f.source,alt->id,alt->id};reject([&]{validate_fusion(bad,views,rate);},"reject fabricated spectral covering veto");
 auto invalid=views;invalid[1].index=0;reject([&]{fuse(invalid,rate);},"reject duplicate view");invalid=views;invalid[1].global.observations[0].decoded.end--;reject([&]{fuse(invalid,rate);},"reject mismatched clock");invalid=views;invalid.pop_back();reject([&]{fuse(invalid,rate);},"reject incomplete views");reject([&]{fuse(views,0);},"reject zero sample rate");
 std::cout<<count<<'/'<<count<<" PASS\n";
}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}}
