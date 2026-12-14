import std;

import hal;
import hal.util;
import resource_list;

int main()
{
  // Set first, so that a failure while initializing the platform blinks the
  // status LED too
  std::set_terminate(terminate_handler);
  initialize_platform();

  using namespace std::chrono_literals;

  auto led = resources::status_led();
  auto console = resources::console();

  hal::write(*console, "Hello from {{ name }}!\n");

  // Toggle the status LED and print a count every half second
  for (hal::u32 count = 0; true; count++) {
    led->level(not led->level());
    hal::print<32>(
      *console, "count = %lu\n", static_cast<unsigned long>(count));
    hal::sleep_for(500ms);
  }
}
