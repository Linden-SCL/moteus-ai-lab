#pragma once
#include "mjlib/micro/persistent_config.h"

namespace mjlib::micro::test {
struct PersistentConfigFixture {
  char pool{}, command_manager{}, write_stream{}, output_buffer[1]{};
  PersistentConfig persistent_config;
};
}
