function m = compute_metrics(t, y, ref)
% Compute step-response metrics for reference step 'ref' (> 0).
% Expected fields: final_val, ss_error, overshoot_pct, rise_time_s (10% to 90% of ref).
m.final_val = y(end);
% BUG 3: ss_error should be ref - y(end), not y(end)
m.ss_error = y(end);
% BUG 4: overshoot_pct should be max(0, (max(y) - ref) / ref * 100)
m.overshoot_pct = max(y);
idx10 = find(y >= 0.1 * ref, 1, 'first');
idx90 = find(y >= 0.9 * ref, 1, 'first');
if isempty(idx10) || isempty(idx90)
    m.rise_time_s = NaN;
else
    m.rise_time_s = t(idx90) - t(idx10);
end
end
