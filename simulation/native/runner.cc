// Desktop runner for the upstream moteus SimulationContext. No device I/O.
#include <cmath>
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <stdexcept>
#include <limits>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif
#if defined(__GNUC__) && __GNUC__ < 11 && !defined(__clang__)
template <class To, class From> To host_bit_cast(From value) {
  static_assert(sizeof(To) == sizeof(From));
  To result;
  std::memcpy(&result, &value, sizeof(result));
  return result;
}
#define __builtin_bit_cast(T, value) host_bit_cast<T>(value)
#endif

#include "fw/test/simulation_fixture.h"

namespace moteus {
volatile uint8_t g_measured_hw_family = 0;
volatile uint8_t g_measured_hw_rev = 7;
}
namespace mjlib::base {
void assertion_failed(const char* expression, const char* filename, int line) {
  std::fprintf(stderr, "%s:%d %s\n", filename, line, expression);
  std::abort();
}
}

float read_value(const char* text, float low, float high) {
  char* end = nullptr;
  float value = std::strtof(text, &end);
  if (text == end || *end || !std::isfinite(value) || value < low || value > high) {
    throw std::invalid_argument("invalid input");
  }
  return value;
}

// Current test: the motor states are sampled at the start of each cycle.
// The controller computes a new voltage request for the following PWM cycle.
int current_test(char** argv) {
  using namespace moteus::test;
  const bool q = std::strcmp(argv[2], "q") == 0;
  if (!q && std::strcmp(argv[2], "d") != 0) return 2;
  const float target = read_value(argv[3], -10, 10);
  if (std::abs(target) < 0.5f) return 2;
  const float bandwidth = read_value(argv[4], 100, 1500);
  const bool locked = std::strcmp(argv[5], "locked") == 0;
  if (!locked && std::strcmp(argv[5], "free") != 0) return 2;
  SimulationContext ctx;
  if (ctx.rate_config_.rate_hz != 30000) return 3;
  if (locked) {
    auto params = ctx.motor_sim_.params();
    // An ideal shaft constraint makes d(omega)/dt = torque / J zero.
    params.J = std::numeric_limits<float>::infinity();
    ctx.motor_sim_ = SpmsmMotorSimulator(params);
  }
  ctx.config_.pid_dq_hz = bandwidth;
  ctx.UpdateDerivedMotorConstants();
  auto command = MakeCurrentCommand();
  ctx.Command(&command);
  for (int tick = 0; tick <= 600; ++tick) {
    if (tick == 60 || tick == 420) {
      const float ref = tick == 60 ? target : 0;
      command = MakeCurrentCommand(q ? 0 : ref, q ? ref : 0);
      ctx.Command(&command);
    }
    if (ctx.status_.mode != moteus::kCurrent) return 4;
    const auto& motor = ctx.motor_sim_;
    const auto phases = motor.phase_currents();
    const float id = motor.i_d(), iq = motor.i_q();
    const float rpm = 60.0f * motor.velocity_rev_s(), torque = motor.torque_em();
    ctx.StepSimulation(&command);
    if (ctx.status_.mode != moteus::kCurrent) return 4;
    const float values[] = {id, iq, ctx.control_.d_V, ctx.control_.q_V,
                            rpm, torque, phases.a, phases.b, phases.c};
    for (auto v : values) if (!std::isfinite(v)) return 5;
    if (std::fwrite(values, sizeof(float), 9, stdout) != 9) return 6;
  }
  return 0;
}

int main(int argc, char** argv) try {
  if (argc != 6) return 2;
#ifdef _WIN32
  _setmode(_fileno(stdout), _O_BINARY);
#endif
  if (std::strcmp(argv[1], "current") == 0) return current_test(argv);
  const float target_deg = read_value(argv[1], 1, 90);
  const float kp = read_value(argv[2], 0.5f, 16);
  const float kd = read_value(argv[3], 0.005f, 0.3f);
  const float inertia = read_value(argv[4], 1, 10);
  const float load = read_value(argv[5], 0, 0.2f);
  using namespace moteus::test;
  SimulationContext ctx;
  if (ctx.rate_config_.rate_hz != 30000) return 3;
  auto parameters = ctx.motor_sim_.params();
  parameters.J *= inertia;
  ctx.motor_sim_ = SpmsmMotorSimulator(parameters);
  ctx.pid_position_config.kp = kp;
  ctx.pid_position_config.kd = kd;
  ctx.pid_position_config.ki = 0;
  auto command = MakePositionCommand(target_deg / 360.0f, 0, 0.3f);
  ctx.Command(&command);
  // One second at 30 kHz. Preserve every cycle for the backend metrics.
  for (int tick = 0; tick <= 30000; ++tick) {
    const auto& motor = ctx.motor_sim_;
    if (ctx.status_.mode != moteus::kPosition) {
      std::fprintf(stderr, "mode=%d fault=%d", int(ctx.status_.mode), int(ctx.status_.fault));
      return 4;
    }
    const float values[] = {360.0f * motor.position_rev(), 360.0f * ctx.status_.position,
                            60.0f * motor.velocity_rev_s(), motor.i_d(), motor.i_q(),
                            motor.torque_em()};
    for (auto v : values) if (!std::isfinite(v)) return 5;
    if (std::fwrite(values, sizeof(float), 6, stdout) != 6) return 6;
    if (tick == 30000) break;
    ctx.external_torque_ = (tick >= 12000 && tick < 18000) ? -load : 0;
    ctx.StepSimulation(&command);
  }
  return 0;
} catch (const std::exception& exc) {
  std::fprintf(stderr, "%s", exc.what());
  return 1;
}
