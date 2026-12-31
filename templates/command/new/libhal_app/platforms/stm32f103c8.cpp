{%- if (platform | default("stm32f103c8")) == "stm32f103c8" -%}
module resource_list;

import std;

import hal;
import hal.arm_mcu.stm32f1;
import hal.arm_mcu.cortex_m;

namespace resources {
hal::static_ref<hal::steady_clock> clock()
{
  static hal::cortex_m::dwt_counter counter(
    hal::stm32f1::frequency(hal::stm32f1::peripheral::cpu));
  return counter;
}

hal::static_ref<hal::output_pin> status_led()
{
  static hal::stm32f1::output_pin led({ .port = 'C', .pin = 13 });
  return led;
}

hal::static_ref<hal::serial> console()
{
  // USART1: TX on PA9, RX on PA10
  static std::array<hal::byte, 128> receive_buffer{};
  static hal::stm32f1::usart usart1(hal::stm32f1::peripheral::usart1,
                                    receive_buffer);
  return usart1;
}
}  // namespace resources

void initialize_platform()
{
  hal::cortex_m::initialize_interrupts<hal::stm32f1::irq::max>();

  // Run the MCU at its maximum clock speed: the 8 MHz crystal times 9 gives
  // 72 MHz.
  hal::stm32f1::configure_clocks(hal::stm32f1::clock_tree{
    .high_speed_external = 8 * mp_units::si::unit_symbols::MHz,
    .pll = {
      .enable = true,
      .source = hal::stm32f1::pll_source::high_speed_external,
      .multiply = hal::stm32f1::pll_multiply::multiply_by_9,
    },
    .system_clock = hal::stm32f1::system_clock_select::pll,
    .ahb = {
      .divider = hal::stm32f1::ahb_divider::divide_by_1,
      .apb1 = {
        .divider = hal::stm32f1::apb_divider::divide_by_2,
      },
      .apb2 = {
        .divider = hal::stm32f1::apb_divider::divide_by_1,
      },
    },
  });

  hal::stm32f1::release_jtag_pins();

  // hal::sleep_for() sleeps the CPU with WFI, woken by SysTick. Constructed
  // after the clocks are configured, since SysTick counts CPU cycles. The
  // waiter installs itself when constructed. It has a clock of its own,
  // because an interrupt must not read the same one.
  static hal::cortex_m::systick_timer timer(
    hal::stm32f1::frequency(hal::stm32f1::peripheral::cpu));
  static hal::cortex_m::dwt_counter wait_clock(
    hal::stm32f1::frequency(hal::stm32f1::peripheral::cpu));
  static hal::cortex_m::wfi_waiter waiter(timer, wait_clock);

  // std::printf(), std::getchar() and the rest of stdio use the console. It's
  // constructed after the clocks, since its baud rate depends on them.
  hal::cortex_m::connect_stdio(resources::console());
}
{% endif -%}
