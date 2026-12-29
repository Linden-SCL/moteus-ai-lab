#pragma once
#include <functional>
#include <vector>

namespace mjlib::micro {
// The host always starts with fresh RAM. Reapply motor configuration on Load.
class PersistentConfig {
 public:
  template <typename T>
  void Register(const char*, T*, std::function<void()> apply) {
    callbacks_.push_back(std::move(apply));
  }
  void Load() {
    for (auto& apply : callbacks_) apply();
  }

 private:
  std::vector<std::function<void()>> callbacks_;
};
}
