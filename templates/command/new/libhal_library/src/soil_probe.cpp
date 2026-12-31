module {{ package_name }};

import std;
import hal;

namespace {{ package_name }}::inline v1 {
soil_probe::soil_probe(hal::ref<hal::adc16> p_adc, settings const& p_settings)
  : m_adc(p_adc)
  , m_settings(p_settings)
{
  if (p_settings.wet.value() <= p_settings.dry.value()) {
    throw hal::argument_out_of_domain(this);
  }
}

hal::upercent16 soil_probe::moisture()
{
  hal::u16 const reading = m_adc->read().value();
  // Also clamps readings outside the range to 0% or 100%
  return hal::scale{ reading, m_settings.dry.value(), m_settings.wet.value() };
}
}  // namespace {{ package_name }}::inline v1
