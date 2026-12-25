% Disposable MATLAB engineering benchmark task (underdamped series RLC; does NOT require satk_initialize for -batch)
R = 10;        % ohms
L = 0.05;      % H
C = 100e-6;    % F
wn = 1 / sqrt(L * C);
zeta = (R / 2) * sqrt(C / L);
wd = wn * sqrt(1 - zeta^2);
os_pct = 100 * exp(-pi * zeta / sqrt(1 - zeta^2));
tp_s = pi / wd;
ts_2pct_s = 4 / (zeta * wn);
fprintf('WN=%.10f ZETA=%.10f WD=%.10f OS_PCT=%.6f TP_S=%.8f TS2_S=%.8f\n', wn, zeta, wd, os_pct, tp_s, ts_2pct_s);
