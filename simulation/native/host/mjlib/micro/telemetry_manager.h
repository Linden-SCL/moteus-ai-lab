#pragma once
namespace mjlib::micro {
// Samples are exported by the runner instead of a transport.
struct TelemetryManager {
  TelemetryManager(void*, void*, void*, char*) {}
  template <typename T>
  void Register(const char*, T*) {}
};
}
