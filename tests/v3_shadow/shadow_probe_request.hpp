#pragma once
#include "fixture_path_policy.hpp"
#include <optional>
#include <utility>
namespace smart_tempo::rhythm_r8c {
// This is an opt-in single-case disposable CI probe, not a production command.
struct Request { std::wstring root; std::size_t index; };
inline std::optional<Request> request(std::wstring_view ci,std::wstring_view opt_in,
 std::wstring_view runner_temp,std::wstring_view token,std::wstring_view index,
 bool legacy_fixture_present,std::size_t count) {
 if(opt_in.empty())return std::nullopt;
 if(ci!=L"true"||opt_in!=L"1"||legacy_fixture_present)throw std::invalid_argument("probe isolation");
 rhythm_r8b::validate_fixture_count(count);
 (void)rhythm_r8b::directory_chain(runner_temp);
 if(token.size()!=32)throw std::invalid_argument("probe token");
 for(auto c:token)if(!rhythm_r8b::ascii_digit(c)&&!(c>=L'a'&&c<=L'f'))throw std::invalid_argument("probe token");
 if(index.empty()||index.size()>3||(index.size()>1&&index.front()==L'0'))throw std::invalid_argument("probe index");
 std::size_t value=0;for(auto c:index){if(!rhythm_r8b::ascii_digit(c))throw std::invalid_argument("probe index");value=value*10+std::size_t(c-L'0');}
 auto root=std::wstring(runner_temp)+L"\\smart-tempo-v3-"+std::wstring(token);
 (void)rhythm_r8b::fixture_path(root,value,count);
 return Request{std::move(root),value};
}
inline std::wstring receipt_path(const Request& r,std::size_t count){
 auto path=rhythm_r8b::fixture_path(r.root,r.index,count);
 // Replace only the fixed leaf prefix and suffix, not the directory.
 auto pos=path.rfind(L'\\');return path.substr(0,pos+1)+L"receipt-"+path.substr(pos+9,3)+L".json";
}
inline std::wstring ready_path(const Request& r,std::size_t count){return receipt_path(r,count)+L".ready";}
// Only a genuinely absent marker permits waiting; all other lookup errors
// and stale output objects terminate the case before opening the decoder.
enum class ProbePath { missing, regular, invalid };
inline bool probe_start(ProbePath marker,ProbePath final,ProbePath partial){
 if(final!=ProbePath::missing||partial!=ProbePath::missing)throw std::invalid_argument("probe output not fresh");
 if(marker==ProbePath::missing)return false;
 if(marker!=ProbePath::regular)throw std::invalid_argument("probe ready marker");
 return true;
}
// One-shot admission. A failed operation cannot be reattempted in this host.
class OneShot {
 bool consumed_=false;
public:
 OneShot()=default;
 OneShot(const OneShot&)=delete;OneShot& operator=(const OneShot&)=delete;
 OneShot(OneShot&&)=delete;OneShot& operator=(OneShot&&)=delete;
 template<class Work,class Publish> void execute(Work&& work,Publish&& publish){
  if(consumed_)throw std::logic_error("probe already consumed");
  consumed_=true;
  auto complete=work();
  if(complete.empty())throw std::runtime_error("empty probe result");
  publish(complete); // publisher must implement atomic/no-replace semantics
 }
};
}
