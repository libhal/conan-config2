import std;

import hal;
import hal.util;
import {{ package_name }};

#include <boost/ut.hpp>

int main()
{
  using namespace boost::ut;

  "moisture() is between the dry and the wet reading"_test = []() {
    // Setup
    hal::upercent16 reading = 0.4f;  // Halfway between dry and wet
    hal::lambda_adc16 adc([&reading]() { return reading; });
    {{ package_name }}::soil_probe probe(adc, { .dry = 0.1f, .wet = 0.7f });

    // Exercise
    auto const damp = probe.moisture();
    reading = 0.0f;  // Below the dry reading
    auto const dry = probe.moisture();
    reading = 0.7f;
    auto const wet = probe.moisture();

    // Verify
    expect(that % 50 == hal::rescale(damp, { 0, 100 }));
    expect(that % 0 == hal::rescale(dry, { 0, 100 }));
    expect(that % 100 == hal::rescale(wet, { 0, 100 }));
  };

  "the constructor throws if dry and wet are swapped"_test = []() {
    // Setup
    hal::lambda_adc16 adc([]() { return hal::upercent16(0.5f); });

    // Exercise + Verify
    expect(throws<hal::argument_out_of_domain>([&adc]() {
      {{ package_name }}::soil_probe probe(adc, { .dry = 0.7f, .wet = 0.1f });
    }));
  };
}
