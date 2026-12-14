// The crash handler, and no heap. Most applications never change this file.

import std;
import hal;
import hal.util;
import resource_list;

// Blinks the status LED forever: two short blinks, then a pause.
//
// Busy-waits on the steady clock, since interrupts may not work anymore.
void terminate_handler() noexcept
{
  auto led = resources::status_led();
  auto clock = resources::clock();
  auto const wait = [&clock](hal::time_duration p_duration) {
    auto const deadline = hal::future_deadline(*clock, p_duration);
    while (clock->uptime() < deadline) {
    }
  };

  while (true) {
    using namespace std::chrono_literals;
    led->level(true);
    wait(100ms);
    led->level(false);
    wait(100ms);
    led->level(true);
    wait(100ms);
    led->level(false);
    wait(1s);
  }
}

// libhal code never allocates. These keep the heap out of the program; delete
// them to use the heap.
void* operator new(std::size_t)
{
  std::terminate();
}

void* operator new[](std::size_t)
{
  std::terminate();
}

void* operator new(std::size_t, std::align_val_t)
{
  std::terminate();
}

void operator delete(void*) noexcept
{
}

void operator delete[](void*) noexcept
{
}

void operator delete(void*, std::size_t) noexcept
{
}

void operator delete[](void*, std::size_t) noexcept
{
}

void operator delete[](void*, std::align_val_t) noexcept
{
}

void operator delete(void*, std::align_val_t) noexcept
{
}
