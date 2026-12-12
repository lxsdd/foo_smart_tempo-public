#include "rhythm_late_selection.hpp"
#include <iostream>
using namespace smart_tempo::rhythm_r5f;
int main(){unsigned n=0;auto check=[&](bool ok,const char* s){if(!ok)throw std::runtime_error(s);++n;std::cout<<"PASS "<<s<<'\n';};auto reject=[&](auto fn,const char* s){bool failed=false;try{fn();}catch(const std::exception&){failed=true;}check(failed,s);};
 std::vector<float> pcm(48000,0.f);for(std::size_t t=1600;t<pcm.size();t+=4000)for(std::size_t j=0;j<64;++j)pcm[t+j]=float(.5*std::sin(j*.8)*std::exp(-double(j)/20));
 reject([]{ShadowSession s(8000,1,0);},"unknown extent rejected");reject([]{ShadowSession s(0,1,10);},"invalid rate rejected");reject([]{ShadowSession s(8000,0,10);},"invalid channels rejected");
 ShadowSession a(8000,1,pcm.size());a.push(0,pcm.data(),pcm.size());auto x=a.finish();check(x.complete&&x.decoded==pcm.size(),"complete decode extent");check(x.views.size()==8,"all perspectives");check(x.decision.source.has_value(),"measured scalar present");
 ShadowSession b(8000,1,pcm.size());for(std::size_t i=0;i<pcm.size();){auto k=std::min<std::size_t>(997,pcm.size()-i);b.push(i,pcm.data()+i,k);i+=k;}auto y=b.finish();check(x.decision.source==y.decision.source&&x.decision.bpm==y.decision.bpm,"chunk invariance exact decision");bool same=true;for(unsigned i=0;i<8;++i){auto& p=x.views[i].global.pulses;auto& q=y.views[i].global.pulses;if(p.size()!=q.size()){same=false;break;}for(std::size_t j=0;j<p.size();++j)same&=p[j].id==q[j].id&&p[j].bpm==q[j].bpm&&p[j].matched==q[j].matched;}check(same,"chunk invariance all source identities");
 ShadowSession eof(8000,1,ShadowSession::DecoderEofExtent{pcm.size()+1000});
 for(std::size_t off=0;off<pcm.size();){auto count=std::min<std::size_t>(997,pcm.size()-off);eof.push(off,pcm.data()+off,count);off+=count;}
 auto actual=eof.finish_decoder_eof();
 check(actual.complete&&actual.expected==pcm.size()&&actual.decoded==pcm.size(),"decoder EOF uses actual extent, not upper bound");
 check(actual.decision.source==x.decision.source&&actual.decision.bpm==x.decision.bpm,"decoder EOF exact terminal parity");
 bool eof_board=true;for(unsigned v=0;v<8;++v){const auto& ap=x.views[v].global.pulses;const auto& bp=actual.views[v].global.pulses;
  if(ap.size()!=bp.size()){eof_board=false;break;}for(std::size_t j=0;j<ap.size();++j)eof_board&=ap[j].id==bp[j].id&&ap[j].bpm==bp[j].bpm&&ap[j].matched==bp[j].matched;}
 check(eof_board,"decoder EOF exact all-view source and observed-frame parity");
 reject([&]{eof.finish_decoder_eof();},"second decoder EOF rejected");
 ShadowSession no_eof(8000,1,ShadowSession::DecoderEofExtent{pcm.size()+1000});no_eof.push(0,pcm.data(),pcm.size());
 reject([&]{no_eof.finish();},"unknown extent cannot use known-length finish");
 reject([&]{no_eof.finish_decoder_eof();},"wrong finish closes session");
 ShadowSession fixed(8000,1,pcm.size());fixed.push(0,pcm.data(),pcm.size()-1);
 reject([&]{fixed.finish_decoder_eof();},"known-length capture cannot use decoder EOF bypass");
 ShadowSession empty(8000,1,ShadowSession::DecoderEofExtent{100});reject([&]{empty.finish_decoder_eof();},"empty decoder EOF rejected");
 ShadowSession capped(8000,1,ShadowSession::DecoderEofExtent{100});reject([&]{capped.push(0,pcm.data(),101);},"decoder bound not truncated");
 reject([&]{capped.finish_decoder_eof();},"over-budget decoder never returns partial result");
 bool cancelled=false;ShadowSession cancelled_eof(8000,1,ShadowSession::DecoderEofExtent{pcm.size()+1000},[&]{if(cancelled)throw std::runtime_error("abort");});
 cancelled_eof.push(0,pcm.data(),pcm.size());cancelled=true;
 reject([&]{cancelled_eof.finish_decoder_eof();},"decoder EOF cancellation rejects result");
 reject([&]{cancelled_eof.finish_decoder_eof();},"cancelled decoder EOF cannot be replayed");
 // Independently reproduce the actual public 20 s pulse_128 WAV carrier.
 // Same quantized PCM16 signal and timing as generate_synthetic_bpm_reference.py.
 // Compare fixed and EOF modes without retroactively relaxing the native 128 gate.
 constexpr unsigned reference_rate=16000;
 std::vector<float> preview_pcm(reference_rate*20,0.f);
 for(unsigned beat=0;;++beat){
  const double t=.25+beat*(60./128.);
  if(t>=20.-.025)break;
  const auto pos=static_cast<std::size_t>(std::nearbyint(t*reference_rate));
  for(unsigned j=0;j<120&&pos+j<preview_pcm.size();++j){
   const auto q=static_cast<int>(19000*((120.-j)/120.)*std::sin(2*3.14159265358979323846*910*j/reference_rate));
   preview_pcm[pos+j]=float(q)/32768.f;
  }
 }
 ShadowSession fixed_preview(reference_rate,1,preview_pcm.size());
 fixed_preview.push(0,preview_pcm.data(),preview_pcm.size());const auto fixed_result=fixed_preview.finish();
 const auto geo=feature_geometry(reference_rate);
 ShadowSession eof_preview(reference_rate,1,ShadowSession::DecoderEofExtent{Frame(geo.fft_size)+360000ULL*geo.hop-1});
 for(std::size_t off=0;off<preview_pcm.size();){const auto k=std::min<std::size_t>(4096,preview_pcm.size()-off);eof_preview.push(off,preview_pcm.data()+off,k);off+=k;}
 const auto preview_result=eof_preview.finish_decoder_eof();
 check(preview_result.complete&&preview_result.decoded==preview_pcm.size()&&
   preview_result.decision.status==fixed_result.decision.status&&
   preview_result.decision.source==fixed_result.decision.source&&
   preview_result.decision.bpm==fixed_result.decision.bpm&&
   preview_result.decision.reason==fixed_result.decision.reason,"public 128 pulse fixed versus actual EOF terminal parity");
 std::cout<<"V3_PREVIEW_REFERENCE_128 BPM="<<preview_result.decision.bpm
          <<" STATUS="<<static_cast<int>(preview_result.decision.status)
          <<" SOURCE="<<(preview_result.decision.source?"MEASURED":"HOLD")
          <<" REASON="<<preview_result.decision.reason<<'\n';
 unsigned observations=0;
 ShadowSession observed(8000,1,pcm.size());observed.push(0,pcm.data(),pcm.size());
 auto z=observed.finish([&](const ShadowResult& value,const FeatureRun& raw,GlobalMeasurements& measured,const Checkpoint& checkpoint){
  std::size_t n=0;for(const auto& view:value.views)n+=view.global.pulses.size();
  check(measured.bound(value.views,value.rate)&&measured.computed()==n,"observer borrows original capture measurement context");
  ++observations;check(value.complete&&value.decision.source==x.decision.source&&raw.decoded.begin==0&&raw.decoded.end==pcm.size()&&!raw.frames.empty(),"research observer sees original complete capture");
  namespace late=smart_tempo::rhythm_late_selection;
  auto evidence=smart_tempo::rhythm_pulse_research::collect_research(value,raw,measured,checkpoint);
  auto trial=late::collect(value,raw,measured,evidence,checkpoint);
  const auto& original=value.views.at(4).global.pulses;
  check(!original.empty()&&trial.roles.size()==original.size(),"late trial preserves every actual raw global candidate");
  bool bound=true;
  for(std::size_t i=0;i<original.size();++i)bound&=trial.roles[i].source==original[i].id&&trial.roles[i].bpm==original[i].bpm;
  check(bound,"late role exact original PCM source identity");
  check(!trial.source||std::any_of(original.begin(),original.end(),[&](const auto& p){return p.id==*trial.source;}),"late scalar witness belongs to same capture");
 });
 check(observations==1&&z.decision.bpm==x.decision.bpm,"one synchronous observation preserves scalar");
 ShadowSession failed_observer(8000,1,pcm.size());failed_observer.push(0,pcm.data(),pcm.size());
 reject([&]{failed_observer.finish([](const ShadowResult&,const FeatureRun&,GlobalMeasurements&,const Checkpoint&){throw std::runtime_error("observer abort");});},"observer error rejects finish");
 reject([&]{failed_observer.finish();},"observer error cannot yield a second result");
 reject([&]{a.finish();},"second finish rejected");reject([&]{a.push(0,pcm.data(),1);},"push after finish rejected");
 ShadowSession c(8000,1,100);c.push(0,pcm.data(),99);reject([&]{c.finish();},"short read rejected");reject([&]{c.push(99,pcm.data(),1);},"short read session closed");
 ShadowSession d(8000,1,100);reject([&]{d.push(1,pcm.data(),99);},"leading gap rejected");reject([&]{d.finish();},"gap poisons session");
 ShadowSession e(8000,1,100);e.push(0,pcm.data(),50);reject([&]{e.push(49,pcm.data(),50);},"overlap rejected");ShadowSession f(8000,1,100);reject([&]{f.push(0,pcm.data(),101);},"track boundary rejected");
 ShadowSession g(8000,1,100);float bad=std::numeric_limits<float>::quiet_NaN();reject([&]{g.push(0,&bad,1);},"nonfinite PCM rejected");
 int calls=0;ShadowSession h(8000,1,pcm.size(),[&]{if(++calls==2)throw std::runtime_error("abort");});reject([&]{h.push(0,pcm.data(),pcm.size());},"abort during PCM block");reject([&]{h.finish();},"aborted session cannot return result");
 bool stop=false;ShadowSession i(8000,1,pcm.size(),[&]{if(stop)throw std::runtime_error("abort");});i.push(0,pcm.data(),pcm.size());stop=true;reject([&]{i.finish();},"abort before analysis");
 reject([&]{ShadowSession j(8000,1,pcm.size(),{},1);},"impossible feature budget rejected before ingestion");std::cout<<"TOTAL "<<n<<"/"<<n<<'\n';}
