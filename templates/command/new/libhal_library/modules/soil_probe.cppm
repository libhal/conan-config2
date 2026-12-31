export module {{ package_name }}:soil_probe;

import hal;

namespace {{ package_name }}::inline v1 {
/**
 * @brief Measures how wet soil is with an analog soil moisture probe
 *
 * The probe's output voltage rises as the soil gets wetter.
 *
 * Usage:
 *
 * ```cpp
 * {{ package_name }}::soil_probe probe(adc, { .dry = 0.1f, .wet = 0.7f });
 * auto const percent = hal::rescale(probe.moisture(), { 0, 100 });
 * ```
 */
export class soil_probe final
{
public:
  /// What the ADC reads at both ends of the probe's range
  struct settings
  {
    /// The reading in dry air
    hal::upercent16 dry;
    /// The reading in a glass of water
    hal::upercent16 wet;
  };

  /**
   * @brief Create a driver for the probe on one ADC channel
   *
   * @param p_adc - the channel that the probe's output is connected to
   * @param p_settings - the probe's readings when it's dry and wet
   * @throws hal::argument_out_of_domain - if `wet` isn't above `dry`
   */
  soil_probe(hal::ref<hal::adc16> p_adc [[clang::lifetimebound]],
             settings const& p_settings);

  /**
   * @brief Measure how wet the soil is
   *
   * @return hal::upercent16 - 0% is as dry as air and 100% is as wet as water
   */
  [[nodiscard]] hal::upercent16 moisture();

private:
  hal::ref<hal::adc16> m_adc;
  settings m_settings;
};
}  // namespace {{ package_name }}::inline v1
