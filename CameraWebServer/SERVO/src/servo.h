#pragma once

namespace ServoModule
{
    bool init();

    bool forward(int servoId);

    bool reverse(int servoId);

    bool stop(int servoId);

    bool isMoving(int servoId);
}