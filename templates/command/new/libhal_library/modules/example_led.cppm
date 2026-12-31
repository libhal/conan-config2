export module {{ package_name }}:example_led;

import hal;

namespace {{ package_name }}::inline v1 {
/**
 * @brief An example driver. Delete it, and write your own.
 *
 * Turns an LED on and off. The LED is on while its pin is low.
 *
 * Usage:
 *
 * ```cpp
 * {{ package_name }}::example_led led(pin);
 * led.on(true);
 * ```
 */
export class example_led final
{
public:
  /**
   * @brief Create a driver for the LED on one output pin
   *
   * @param p_pin - the pin that the LED is connected to
   */
  explicit example_led(hal::ref<hal::output_pin> p_pin
                       [[clang::lifetimebound]]);

  /**
   * @brief Turn the LED on or off
   *
   * @param p_on - true turns the LED on, false turns it off
   */
  void on(bool p_on);

private:
  hal::ref<hal::output_pin> m_pin;
};
}  // namespace {{ package_name }}::inline v1
