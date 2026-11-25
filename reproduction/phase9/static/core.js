"use strict";

/* Pure helpers shared by the interface and its browser self-test. */
(function (global) {
  const Core = {};

  Core.TICK_RATE_HZ = 20;

  Core.clampTick = function (length, tick) {
    if (!Number.isFinite(tick) || length <= 0) return 0;
    return Math.max(0, Math.min(length - 1, Math.round(tick)));
  };

  Core.timeAt = function (timeline, tick) {
    if (!timeline || !timeline.length) return 0;
    return timeline[Core.clampTick(timeline.length, tick)];
  };

  Core.createClock = function (length) {
    return { tick: 0, playing: false, speed: 1, length: Math.max(0, length | 0) };
  };

  Core.advance = function (clock, elapsedSeconds) {
    const length = clock.length;
    if (length <= 0) return { tick: 0, playing: false };
    if (!clock.playing) {
      return { tick: clock.tick, playing: clock.playing };
    }
    const next = clock.tick + elapsedSeconds * Core.TICK_RATE_HZ * clock.speed;
    if (next >= length - 1) {
      return { tick: length - 1, playing: false };
    }
    return { tick: next, playing: true };
  };

  Core.setPlaying = function (clock, playing) {
    if (!clock.length) return { tick: 0, playing: false };
    return { tick: clock.tick, playing: Boolean(playing) };
  };

  Core.seek = function (clock, tick) {
    return { tick: Core.clampTick(clock.length, tick), playing: clock.playing };
  };

  Core.alignedTicks = function (left, right) {
    return Math.min((left && left.length) || 0, (right && right.length) || 0);
  };

  Core.scaleFor = function (series) {
    const values = series.filter((value) => Number.isFinite(value));
    if (!values.length) return { min: 0, max: 1 };
    const min = Math.min(...values);
    const max = Math.max(...values);
    if (Math.abs(max - min) < 1e-9) return { min: min - 0.5, max: max + 0.5 };
    return { min, max };
  };

  Core.formatTime = function (value, digits) {
    if (!Number.isFinite(value)) return "n/a";
    return `${value.toFixed(digits === undefined ? 2 : digits)} s`;
  };

  Core.formatValue = function (value, digits, unit) {
    if (!Number.isFinite(value)) return "unavailable";
    return `${value.toFixed(digits === undefined ? 2 : digits)}${unit || ""}`;
  };

  global.RA9Core = Core;
})(typeof window !== "undefined" ? window : globalThis);
