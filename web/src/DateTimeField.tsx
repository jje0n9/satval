import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import { CalendarDays, ChevronLeft, ChevronRight, X } from "lucide-react";
import {
  dateKey,
  daysInMonth,
  moveDate,
  moveMonth,
  pad,
  updateUtc,
  utcParts,
} from "./datetime";

export default function DateTimeField({
  label,
  value,
  onChange,
  disabled = false,
}: {
  label: string;
  value: unknown;
  onChange: (value: string) => void;
  disabled?: boolean;
}) {
  const parts = utcParts(value);
  const today = new Date().toISOString().slice(0, 10);
  const [open, setOpen] = useState(false);
  const [focused, setFocused] = useState(parts?.date || today);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const dayFocus = useRef(false);
  const id = useId();
  const year = Number(focused.slice(0, 4)),
    month = Number(focused.slice(5, 7)) - 1;
  const firstWeekday = new Date(
    `${dateKey(year, month, 1)}T00:00:00Z`,
  ).getUTCDay();
  const count = daysInMonth(year, month);
  const cells = Array.from(
    { length: Math.ceil((firstWeekday + count) / 7) * 7 },
    (_, index) => {
      const day = index - firstWeekday + 1;
      return day > 0 && day <= count ? dateKey(year, month, day) : null;
    },
  );
  const close = () => {
    setOpen(false);
    trigger.current?.focus();
  };
  useEffect(() => {
    if (!open) return;
    const outside = (e: PointerEvent) => {
      if (!root.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("pointerdown", outside);
    return () => document.removeEventListener("pointerdown", outside);
  }, [open]);
  useEffect(() => {
    if (open && dayFocus.current) {
      root.current
        ?.querySelector<HTMLButtonElement>(`[data-date="${focused}"]`)
        ?.focus();
      dayFocus.current = false;
    }
  }, [open, focused]);
  const navigate = (next: string, focusDay = false) => {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(next)) return;
    if (Number(next.slice(0, 4)) < 1 || Number(next.slice(0, 4)) > 9999) return;
    dayFocus.current = focusDay;
    setFocused(next);
  };
  const choose = (date: string) => {
    onChange(updateUtc(value, { date }));
    close();
  };
  const dayKey = (e: KeyboardEvent, date: string) => {
    const weekday = new Date(`${date}T00:00:00Z`).getUTCDay();
    const days: Record<string, number> = {
      ArrowLeft: -1,
      ArrowRight: 1,
      ArrowUp: -7,
      ArrowDown: 7,
      Home: -weekday,
      End: 6 - weekday,
    };
    if (e.key in days) {
      e.preventDefault();
      navigate(moveDate(date, days[e.key]), true);
    }
    if (e.key === "PageUp" || e.key === "PageDown") {
      e.preventDefault();
      navigate(
        moveMonth(date, (e.key === "PageUp" ? -1 : 1) * (e.shiftKey ? 12 : 1)),
        true,
      );
    }
  };
  return (
    <div
      ref={root}
      className="datetime-field"
      role="group"
      aria-labelledby={`${id}-label`}
      onBlur={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget as Node)) setOpen(false);
      }}
      onKeyDown={(e) => {
        if (open && e.key === "Escape") {
          e.preventDefault();
          e.stopPropagation();
          close();
        }
      }}
    >
      <span className="datetime-label" id={`${id}-label`}>
        {label}
        <span className="utc-badge">UTC</span>
      </span>
      <button
        ref={trigger}
        type="button"
        className={`date-trigger ${open ? "active" : ""}`}
        disabled={disabled}
        aria-label={`${label} 날짜 선택${parts ? `, ${parts.date}` : ""}`}
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-controls={open ? `${id}-calendar` : undefined}
        onClick={() => {
          if (open) close();
          else {
            setFocused(parts?.date || today);
            dayFocus.current = true;
            setOpen(true);
          }
        }}
      >
        <CalendarDays size={17} />
        <span>{parts ? parts.date.replaceAll("-", ". ") : "날짜 선택"}</span>
        <span className="date-trigger-hint">달력</span>
      </button>
      <div className="time-controls" aria-label={`${label} 시간`}>
        {(
          [
            ["hour", "시", 24],
            ["minute", "분", 60],
            ["second", "초", 60],
          ] as const
        ).map(([key, unit, length]) => (
          <label key={key}>
            <select
              aria-label={`${label} ${unit}`}
              disabled={disabled || !parts}
              value={parts?.[key] || "00"}
              onChange={(e) =>
                onChange(updateUtc(value, { [key]: e.target.value }))
              }
            >
              {Array.from({ length }, (_, n) => (
                <option key={n} value={pad(n)}>
                  {pad(n)}
                </option>
              ))}
            </select>
            <span>{unit}</span>
          </label>
        ))}
      </div>
      {Boolean(value) && !parts && (
        <p className="form-error">
          기존 시각을 읽을 수 없습니다. 달력에서 날짜를 다시 선택해 주세요.
        </p>
      )}
      {open && (
        <div
          className="calendar-popover"
          role="dialog"
          id={`${id}-calendar`}
          aria-label={`${label} 달력`}
        >
          <div className="calendar-heading">
            <strong>
              날짜 선택 <span>UTC</span>
            </strong>
            <button
              type="button"
              className="icon-button"
              aria-label="달력 닫기"
              onClick={close}
            >
              <X size={15} />
            </button>
          </div>
          <div className="calendar-navigation">
            <button
              type="button"
              className="icon-button"
              aria-label="이전 달"
              disabled={year === 1 && month === 0}
              onClick={() => navigate(moveMonth(focused, -1))}
            >
              <ChevronLeft size={17} />
            </button>
            <select
              aria-label="연도"
              value={year}
              onChange={(e) =>
                navigate(
                  dateKey(
                    +e.target.value,
                    month,
                    Math.min(
                      +focused.slice(8),
                      daysInMonth(+e.target.value, month),
                    ),
                  ),
                )
              }
            >
              {Array.from(
                { length: Math.max(2100, year) - Math.min(1900, year) + 1 },
                (_, i) => Math.min(1900, year) + i,
              ).map((y) => (
                <option key={y} value={y}>
                  {y}년
                </option>
              ))}
            </select>
            <select
              aria-label="월"
              value={month}
              onChange={(e) =>
                navigate(
                  dateKey(
                    year,
                    +e.target.value,
                    Math.min(
                      +focused.slice(8),
                      daysInMonth(year, +e.target.value),
                    ),
                  ),
                )
              }
            >
              {Array.from({ length: 12 }, (_, m) => (
                <option key={m} value={m}>
                  {m + 1}월
                </option>
              ))}
            </select>
            <button
              type="button"
              className="icon-button"
              aria-label="다음 달"
              disabled={year === 9999 && month === 11}
              onClick={() => navigate(moveMonth(focused, 1))}
            >
              <ChevronRight size={17} />
            </button>
          </div>
          <span className="sr-only" aria-live="polite" id={`${id}-month`}>
            {year}년 {month + 1}월
          </span>
          <table
            className="calendar-grid"
            role="grid"
            aria-labelledby={`${id}-month`}
          >
            <thead>
              <tr>
                {["일", "월", "화", "수", "목", "금", "토"].map((day) => (
                  <th key={day} scope="col" abbr={`${day}요일`}>
                    {day}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {Array.from({ length: cells.length / 7 }, (_, week) => (
                <tr key={week}>
                  {cells.slice(week * 7, week * 7 + 7).map((date, column) => (
                    <td
                      key={column}
                      aria-selected={date ? date === parts?.date : undefined}
                    >
                      {date && (
                        <button
                          type="button"
                          data-date={date}
                          aria-label={`${date} 선택`}
                          aria-current={date === today ? "date" : undefined}
                          className={`${date === parts?.date ? "selected" : ""} ${date === today ? "today" : ""}`}
                          tabIndex={date === focused ? 0 : -1}
                          onFocus={() => setFocused(date)}
                          onKeyDown={(e) => dayKey(e, date)}
                          onClick={() => choose(date)}
                        >
                          {Number(date.slice(8))}
                        </button>
                      )}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          <div className="calendar-footer">
            <button
              type="button"
              className="text-button"
              onClick={() => choose(today)}
            >
              오늘 (UTC)
            </button>
            <button
              type="button"
              className="text-button"
              onClick={() => {
                onChange("");
                close();
              }}
            >
              지우기
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
