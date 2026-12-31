import std;

import hal;
import hal.util;
import {{ package_name }};

#include <boost/ut.hpp>

int main()
{
  using namespace boost::ut;

  "on() sets the pin low, which turns the LED on"_test = []() {
    // Setup
    bool level = true;
    hal::lambda_output_pin pin(hal::output_pin_lambdas{
      .configure = [](hal::pin_settings const&) {},
      .level = [&level](bool p_high) { level = p_high; },
      .read_level = [&level]() { return level; },
    });
    {{ package_name }}::example_led led(pin);

    // Exercise
    led.on(true);
    auto const level_when_on = level;
    led.on(false);
    auto const level_when_off = level;

    // Verify
    expect(not level_when_on);
    expect(level_when_off);
  };
}
