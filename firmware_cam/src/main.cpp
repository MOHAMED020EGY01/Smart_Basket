#include <Arduino.h>
#include "WORKFLOW/workflow.h"
#include "TEST/test_server_cam.h"

void setup()
{
    Workflow::init();
    TestServerCam::init();
}

void loop()
{
    Workflow::update();
    TestServerCam::update();
}
