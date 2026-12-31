module {{ package_name }};

import std;
import hal;

namespace {{ package_name }}::inline v1 {
example_led::example_led(hal::ref<hal::output_pin> p_pin)
  : m_pin(p_pin)
{
}

void example_led::on(bool p_on)
{
  m_pin->level(not p_on);
}
}  // namespace {{ package_name }}::inline v1
