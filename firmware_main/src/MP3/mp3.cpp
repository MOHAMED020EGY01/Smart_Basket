#include "mp3.h"
#include "../CONFIG/pins.h"
#include "../CONFIG/timing_config.h"

#include <DFRobotDFPlayerMini.h>

namespace MP3Module
{
    static HardwareSerial MP3Serial(1);
    static DFRobotDFPlayerMini player;
    static bool isInitialized = false;

    bool init()
    {
        MP3Serial.begin(TimingConfig::MP3_SERIAL_BAUD, SERIAL_8N1, Pins::MP3_RX_PIN, Pins::MP3_TX_PIN);

        // player.begin(serial, isACK, doReset) -> use isACK=false, doReset=false for fast non-blocking startup
        if (!player.begin(MP3Serial, false, false))
        {
            isInitialized = false;
            return false;
        }

        isInitialized = true;
        player.volume(25); // Default volume (0..30)
        return true;
    }

    void setVolume(uint8_t volume)
    {
        if (isInitialized)
        {
            if (volume > 30) volume = 30;
            player.volume(volume);
        }
    }

    void play(SoundEvent sound)
    {
        if (isInitialized)
        {
            // DFPlayer file index matches the sound number (1..5)
            player.playMp3Folder(static_cast<int>(sound));
        }
    }

    void playScan()
    {
        play(SoundEvent::SCAN);
    }

    void playAccepted()
    {
        play(SoundEvent::ACCEPTED);
    }

    void playThanks()
    {
        play(SoundEvent::THANKS);
    }

    void playReject()
    {
        play(SoundEvent::REJECT);
    }

    void playError()
    {
        play(SoundEvent::ERROR);
    }

    void stop()
    {
        if (isInitialized)
        {
            player.stop();
        }
    }

    void playTrack(uint8_t trackNumber)
    {
        if (isInitialized && trackNumber > 0)
        {
            player.playMp3Folder(trackNumber);
        }
    }

    bool isOnline()
    {
        return isInitialized;
    }
}
