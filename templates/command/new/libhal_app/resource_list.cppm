export module resource_list;

import hal;

// The drivers the application uses. Each board's file in platforms/
// implements these functions. A function returns a driver that the board file
// keeps in static storage; hal::static_ref proves that at compile time.
//
// Add a function here for each driver the application needs, then implement
// it in every board file.
export namespace resources {
hal::static_ref<hal::steady_clock> clock();
hal::static_ref<hal::output_pin> status_led();
hal::static_ref<hal::serial> console();
}  // namespace resources

// Sets up clocks, interrupts and anything else every driver needs first.
// Each board file implements it.
export void initialize_platform();

// Called when the program can't continue, such as an uncaught exception.
// Implemented in runtime.cpp. extern "C++" keeps it in the global module, so
// that the plain source file runtime.cpp can define it.
export extern "C++" [[noreturn]] void terminate_handler() noexcept;
