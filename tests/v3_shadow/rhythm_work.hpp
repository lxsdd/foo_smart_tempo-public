#pragma once
#include <functional>
#include <cstddef>
namespace smart_tempo::rhythm_r1 {
// Cooperative cancellation only: no wall-clock or hard real-time guarantee.
// A callback may throw; callers must keep input boards immutable throughout.
using Checkpoint=std::function<void()>;
class WorkPoll {
 const Checkpoint& callback_;
 std::size_t count_=0;
public:
 // Borrow only a callback whose lifetime spans this poll. In particular,
 // a temporary std::function must not leave a dangling reference.
 explicit WorkPoll(const Checkpoint& callback):callback_(callback){}
 WorkPoll(const Checkpoint&&)=delete;
 void check(){if(callback_)callback_();}
 void tick(){if(callback_&&++count_==256){count_=0;callback_();}}
};
} // namespace
