% Driver for independent MATLAB R2025b verification
[t, y, u] = pid_plant_sim(1.5, 2.0, 0.1, 1.0, 5.0, 0.01);
m = compute_metrics(t, y, 1.0);
fprintf('FINAL=%.8f SS_ERR=%.8f OS_PCT=%.6f RISE_S=%.6f\n', m.final_val, m.ss_error, m.overshoot_pct, m.rise_time_s);
