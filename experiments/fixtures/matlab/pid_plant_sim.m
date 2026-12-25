function [t, y, u] = pid_plant_sim(Kp, Ki, Kd, ref, T_end, dt)
% Discrete PID simulation of first-order plant: tau * dy/dt + y = K * u
% Plant parameters: K = 2.0, tau = 0.5 s
K = 2.0;
tau = 0.5;
N = floor(T_end / dt) + 1;
t = (0:N-1)' * dt;
y = zeros(N, 1);
u = zeros(N, 1);
integral_err = 0;
prev_err = 0;
for k = 2:N
    err = ref - y(k-1);
    % BUG 1: missing * dt on integral accumulation
    integral_err = integral_err + err;
    % BUG 2: derivative term uses err instead of (err - prev_err) / dt
    deriv_err = err;
    u(k) = Kp * err + Ki * integral_err + Kd * deriv_err;
    dy = (-y(k-1) + K * u(k)) / tau;
    y(k) = y(k-1) + dy * dt;
    prev_err = err;
end
end
