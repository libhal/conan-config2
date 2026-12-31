import hal;
import hal.util;
import {{ package_name }};

int main()
{
  // Use each driver of the library once
  bool level = true;
  hal::lambda_output_pin pin(hal::output_pin_lambdas{
    .configure = [](hal::pin_settings const&) {},
    .level = [&level](bool p_high) { level = p_high; },
    .read_level = [&level]() { return level; },
  });
  {{ package_name }}::example_led led(pin);
  led.on(true);
  return level ? 1 : 0;
}
