// The crash handler, for every platform. Most applications never change this
// file.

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
