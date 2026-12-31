import hal;
import hal.util;
import {{ package_name }};

int main()
{
  hal::lambda_adc16 adc([]() { return hal::upercent16(0.5f); });
  {{ package_name }}::soil_probe probe(adc, { .dry = 0.1f, .wet = 0.7f });
  return probe.moisture().value() > 0 ? 0 : 1;
}
