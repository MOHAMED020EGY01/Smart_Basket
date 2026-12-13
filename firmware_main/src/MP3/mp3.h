#pragma once

#include <Arduino.h>

// =============================================================================
// firmware_main/src/MP3/mp3.h
//
// DFPlayer Mini MP3 driver using HardwareSerial(1) on pins 33 (RX) / 32 (TX).
// Non-blocking; any new play call immediately interrupts any currently playing sound.
//
// Sound Map (DOC/Workflow/Workflow.md §5.4):
//   0001.mp3 -> SCAN
//   0002.mp3 -> ACCEPTED
//   0003.mp3 -> THANK YOU
//   0004.mp3 -> REJECT
//   0005.mp3 -> ERROR
// =============================================================================

enum class SoundEvent : uint8_t
{
    SCAN = 1,
    ACCEPTED = 2,
    THANKS = 3,
    REJECT = 4,
    ERROR = 5
};

namespace MP3Module
{
    bool init();

    // Plays the requested sound immediately (interrupts previous sound)
    void play(SoundEvent sound);

    void playScan();
    void playAccepted();
    void playThanks();
    void playReject();
    void playError();

    // Sets playback volume (0..30)
    void setVolume(uint8_t volume);

    void stop();
    void playTrack(uint8_t trackNumber);
    bool isOnline();
}
