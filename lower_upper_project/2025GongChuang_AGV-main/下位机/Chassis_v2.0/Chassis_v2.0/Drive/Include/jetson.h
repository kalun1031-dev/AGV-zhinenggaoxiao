#ifndef __JETSON_H
#define __JETSON_H

#include "stm32f4xx.h"

extern volatile float ServoAngle[4];
extern volatile uint8_t new_srevocmd_received;

extern uint8_t CarReached[4];
extern uint8_t RotateReached[4];

typedef struct 
{
    volatile uint16_t Line_X;
    volatile uint16_t Line_Y;
    volatile uint8_t Line_time;
    volatile int16_t Rel_X;
    volatile int16_t Rel_Y;
    volatile uint8_t Rel_time;
    volatile float circle_x;
    volatile float circle_y;
    volatile uint8_t poscali_enable;
    volatile uint8_t poscali_dir;
    volatile uint8_t clear_gyroerr_sta;
    volatile int16_t rotate_angle;
    volatile uint8_t rotate_speed;
    volatile uint8_t LED_sta;
} JetsonData;

typedef struct 
{
    volatile uint8_t new_linemove_cmd_received;
    volatile uint8_t new_relmove_cmd_received;
    volatile uint8_t new_poscali_cmd_received;
    volatile uint8_t new_clear_gyroerr_cmd_received;
    volatile uint8_t new_rotate_cmd_received;
    volatile uint8_t new_LED_cmd_received;
} JetsonFlag;

void Jetson_Init_U5(void);
void DataProcess(uint8_t *data, uint16_t length);
void Jetson_SendArray(uint8_t *array, uint16_t length);
void PoscaliEnable(uint8_t sta);
void PoscaliDirChoose(uint8_t dir);


#endif
