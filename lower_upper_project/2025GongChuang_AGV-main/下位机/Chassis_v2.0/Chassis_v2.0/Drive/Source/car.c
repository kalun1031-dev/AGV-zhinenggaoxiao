#include "task.h"

extern CAR car;
extern Flag flag;
extern PID_TypeDef pid;
extern PID_TypeDef pid_rotate;
extern CarCtrl_Line line;
extern CarCtrl_Curve curve;
extern JetsonData jsdata;
extern TxPack txpack;

float DIRs[4][2] = {{0.0f, 1.0f}, {0.0f, -1.0f}, {-1.0f, 0.0f}, {1.0f, 0.0f}};

//小车速度控制    // mm/s  mm/s  wrong  degree
void Car_Move(float Speed_X, float Speed_Y, float Speed_Omega,float current_yawangle)
{
	float speed_cal[4];
	float angle_in_radians = current_yawangle * (pi / 180.0f);
	float sin_ang = arm_sin_f32(angle_in_radians);
	float cos_ang = arm_cos_f32(angle_in_radians);
	float u = Speed_X * cos_ang + Speed_Y * sin_ang;
	float v = -Speed_X * sin_ang + Speed_Y * cos_ang;
	float x_rpm = (u/(Wheel_Diameter*pi)) * 60.0f;
	float y_rpm = (v/(Wheel_Diameter*pi)) * 60.0f;
	float speed_omega_cal = Speed_Omega*30/pi * 0.46f;

	/* Omni wheel mapping for the current chassis:
	 * M1/M2 drive forward-back, M3/M4 drive left-right,
	 * and all four wheels drive together for rotation.
	 */
	speed_cal[0] = y_rpm + speed_omega_cal;
	speed_cal[1] = -y_rpm + speed_omega_cal;
	speed_cal[2] = x_rpm + speed_omega_cal;
	speed_cal[3] = -x_rpm + speed_omega_cal;

	MotorA_Move(speed_cal[0]);
	MotorB_Move(speed_cal[1]);
	MotorC_Move(speed_cal[2]);
	MotorD_Move(speed_cal[3]);
}

// 单轮独立控制 (新增) - motor=1~4, speed单位rpm(可负值反�?
void Car_SingleMotorMove(uint8_t motor, float speed_rpm)
{
	switch(motor)
	{
		case 1: MotorA_Move(speed_rpm); break;
		case 2: MotorB_Move(speed_rpm); break;
		case 3: MotorC_Move(speed_rpm); break;
		case 4: MotorD_Move(speed_rpm); break;
		default: break;
	}
}

// 单轮停止
void Car_SingleMotorStop(uint8_t motor)
{
	Car_SingleMotorMove(motor, 0.0f);
}

// 全部轮子停止
void Car_AllMotorsStop(void)
{
	MotorA_Move(0.0f);
	MotorB_Move(0.0f);
	MotorC_Move(0.0f);
	MotorD_Move(0.0f);
}

void Car_Rotate(int16_t angle, uint8_t speed)
{
	if(angle < -180 || angle > 180) return;
	if(flag.car_in_task == 0)
	{
		pid_rotate.setpoint = (float)angle;
		car.set_yawangle = (float)angle;
		car.rotate_limitspeed = speed;
		flag.car_in_task = 3;
	}
}

void Car_Poscali_Start_or_Stop(uint8_t state)
{
	if(state == 1)
	{
		flag.car_in_task = 2;
	}
	else if(state == 0)
	{
		flag.car_in_task = 0;
		jsdata.circle_x = 0;
		jsdata.circle_y = 0;
		txpack.floats[1] = jsdata.circle_x;
        txpack.floats[2] = jsdata.circle_y;
	}
}

void Car_Enable(bool sta)
{
	if(sta)
	{
		GPIO_ResetBits(MotorA_EN_PORT,MotorA_EN);
		GPIO_ResetBits(MotorB_EN_PORT,MotorB_EN);
		GPIO_ResetBits(MotorC_EN_PORT,MotorC_EN);
		GPIO_ResetBits(MotorD_EN_PORT,MotorD_EN);
	}
	else
	{
		GPIO_SetBits(MotorA_EN_PORT,MotorA_EN);
		GPIO_SetBits(MotorB_EN_PORT,MotorB_EN);
		GPIO_SetBits(MotorC_EN_PORT,MotorC_EN);
		GPIO_SetBits(MotorD_EN_PORT,MotorD_EN);
	}
}

void Car_Absolute_Pos_Ctrl_Line(uint16_t target_x, uint16_t target_y, uint8_t time)
{
	pid.integral = 0;
	pid.previous_error = 0;
	float distance;
	float dx = (float)((int32_t)target_x - (int32_t)car.last_x);
	float dy = (float)((int32_t)target_y - (int32_t)car.last_y);
	arm_sqrt_f32(dx * dx + dy * dy, &distance);

	if(distance < 1.0f || time == 0 || flag.car_in_task == 1 || flag.car_in_task == 3) return;

	car.current_X = target_x;
	car.current_Y = target_y;
	car.back_X = car.last_x;
	car.back_Y = car.last_y;
	car.back_time = time;
	line.Max_Speed_Total = (1.02f * distance + 2.0f)/((float)time/20.0f);
	line.target_time_count_Total = (uint16_t)time * 20U;
	line.X_Comp = dx / distance;
	line.Y_Comp = dy / distance;
	car.move_mode = LINE;
    flag.car_in_task = 1;
    Move_Time_Cmd(1);
	car.last_x = target_x;
	car.last_y = target_y;
}

void Car_Relative_Pos_Ctrl_Line(int16_t rel_x, int16_t rel_y, uint8_t time)
{
	pid.integral = 0;
	pid.previous_error = 0;
	float distance;
	float dx = (float)rel_x;
	float dy = (float)rel_y;
	arm_sqrt_f32(dx * dx + dy * dy, &distance);

	if(distance < 1.0f || time == 0 || flag.car_in_task == 1 || flag.car_in_task == 3) return;

    line.Max_Speed_Total = (1.02f * distance + 2.0f)/((float)time/20.0f);
    line.target_time_count_Total = (uint16_t)time * 20U;
    line.X_Comp = dx / distance;
    line.Y_Comp = dy / distance;
    car.move_mode = LINE;
    flag.car_in_task = 1;
    Move_Time_Cmd(1);
}
