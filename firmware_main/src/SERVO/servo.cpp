#include "servo.h"
#include "../CONFIG/pins.h"
#include "../CONFIG/timing_config.h"

namespace ServoModule
{
    constexpr uint8_t LEDC_CHANNEL_DOOR1  = 0;
    constexpr uint8_t LEDC_CHANNEL_DOOR2  = 1;
    constexpr uint8_t LEDC_CHANNEL_DOOR3  = 2;

    static uint32_t pulseToDuty(uint32_t pulseUs)
    {
        constexpr uint32_t PERIOD_US = 1000000UL / TimingConfig::PWM_FREQUENCY_HZ;
        constexpr uint32_t MAX_DUTY  = (1UL << TimingConfig::PWM_RESOLUTION_BITS) - 1;
        return (pulseUs * MAX_DUTY) / PERIOD_US;
    }

    static int getChannel(DoorId door)
    {
        switch (door)
        {
            case DoorId::DOOR1:  return LEDC_CHANNEL_DOOR1;
            case DoorId::DOOR2:  return LEDC_CHANNEL_DOOR2;
            case DoorId::DOOR3:  return LEDC_CHANNEL_DOOR3;
            default:             return -1;
        }
    }

    static void writePulse(DoorId door, uint32_t pulseUs)
    {
        const int channel = getChannel(door);
        if (channel < 0) return;
        const uint32_t duty = pulseToDuty(pulseUs);
        ledcWrite(static_cast<uint8_t>(channel), duty);
    }

    bool init()
    {
        ledcSetup(LEDC_CHANNEL_DOOR1, TimingConfig::PWM_FREQUENCY_HZ, TimingConfig::PWM_RESOLUTION_BITS);
        ledcAttachPin(Pins::SERVO_DOOR1_PIN, LEDC_CHANNEL_DOOR1);

        ledcSetup(LEDC_CHANNEL_DOOR2, TimingConfig::PWM_FREQUENCY_HZ, TimingConfig::PWM_RESOLUTION_BITS);
        ledcAttachPin(Pins::SERVO_DOOR2_PIN, LEDC_CHANNEL_DOOR2);

        ledcSetup(LEDC_CHANNEL_DOOR3, TimingConfig::PWM_FREQUENCY_HZ, TimingConfig::PWM_RESOLUTION_BITS);
        ledcAttachPin(Pins::SERVO_DOOR3_PIN, LEDC_CHANNEL_DOOR3);

        stopAll();
        return true;
    }

    void open(DoorId door)
    {
        writePulse(door, TimingConfig::SERVO_OPEN_PULSE_US);
    }

    void close(DoorId door)
    {
        writePulse(door, TimingConfig::SERVO_CLOSE_PULSE_US);
    }

    void stop(DoorId door)
    {
        writePulse(door, TimingConfig::SERVO_STOP_PULSE_US);
    }

    void stopAll()
    {
        stop(DoorId::DOOR1);
        stop(DoorId::DOOR2);
        stop(DoorId::DOOR3);
    }
}
