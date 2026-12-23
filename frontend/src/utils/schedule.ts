import type { PostItem, PostType } from '../types/post'

export interface ScheduleSlot {
  dateKey: string // YYYY-MM-DD (local)
  dayShort: string // Пн, Ср, Пт, Сб
  dayFull: string
  dateDisplay: string // DD.MM
  postType: PostType
  isSaturday: boolean
  isToday: boolean
  isPast: boolean
  defaultIso: string // YYYY-MM-DD at 18:00 local -> ISO UTC
}

export interface ScheduleWeek {
  label: string
  slots: ScheduleSlot[]
}

const WEEKDAY_META: Record<number, { short: string; full: string; postType: PostType }> = {
  1: { short: 'Пн', full: 'Понеділок', postType: 'music' },
  3: { short: 'Ср', full: 'Середа', postType: 'music' },
  5: { short: 'Пт', full: 'Пʼятниця', postType: 'music' },
  6: { short: 'Сб', full: 'Субота', postType: 'interactive' },
}

const SCHEDULE_DAY_OFFSETS = [0, 2, 4, 5] // Mon, Wed, Fri, Sat relative to Monday
export const DEFAULT_PUBLISH_TIME = '18:00'

function pad2(n: number): string {
  return String(n).padStart(2, '0')
}

export function toLocalDateKey(date: Date): string {
  return `${date.getFullYear()}-${pad2(date.getMonth() + 1)}-${pad2(date.getDate())}`
}

export function isoToLocalDateKey(iso: string | null | undefined): string | null {
  if (!iso) return null
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return null
  return toLocalDateKey(d)
}

export function isoToLocalTime(iso: string | null | undefined): string {
  if (!iso) return DEFAULT_PUBLISH_TIME
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return DEFAULT_PUBLISH_TIME
  return `${pad2(d.getHours())}:${pad2(d.getMinutes())}`
}

export function combineLocalDateAndTimeToIso(
  dateKey: string,
  timeStr: string = DEFAULT_PUBLISH_TIME,
): string | null {
  const dateParts = dateKey.split('-').map(Number)
  const timeParts = timeStr.split(':').map(Number)
  if (dateParts.length !== 3 || dateParts.some((n) => Number.isNaN(n))) return null
  const [year, month, day] = dateParts
  const hours = !Number.isNaN(timeParts[0]) ? timeParts[0]! : 18
  const minutes = !Number.isNaN(timeParts[1]) ? timeParts[1]! : 0
  const localDate = new Date(year!, month! - 1, day!, hours, minutes, 0, 0)
  if (Number.isNaN(localDate.getTime())) return null
  return localDate.toISOString()
}

export function formatScheduledBadge(iso: string | null | undefined): string | null {
  if (!iso) return null
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return null
  const weekdayNames = ['Нд', 'Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб']
  const wd = weekdayNames[d.getDay()] || ''
  return `${wd}, ${pad2(d.getDate())}.${pad2(d.getMonth() + 1)} · ${pad2(d.getHours())}:${pad2(d.getMinutes())}`
}

function getMondayOfWeek(refDate: Date): Date {
  const d = new Date(refDate.getFullYear(), refDate.getMonth(), refDate.getDate())
  const day = d.getDay() // 0=Sun..6=Sat
  const diff = day === 0 ? -6 : 1 - day
  d.setDate(d.getDate() + diff)
  return d
}

export function getScheduleWeeks(weekOffset = 0, numWeeks = 2): ScheduleWeek[] {
  const now = new Date()
  const todayKey = toLocalDateKey(now)
  const baseMonday = getMondayOfWeek(now)
  baseMonday.setDate(baseMonday.getDate() + weekOffset * 7)

  const weeks: ScheduleWeek[] = []
  for (let w = 0; w < numWeeks; w++) {
    const monday = new Date(baseMonday)
    monday.setDate(baseMonday.getDate() + w * 7)
    const sunday = new Date(monday)
    sunday.setDate(monday.getDate() + 6)

    const label = `${pad2(monday.getDate())}.${pad2(monday.getMonth() + 1)} — ${pad2(sunday.getDate())}.${pad2(sunday.getMonth() + 1)}.${sunday.getFullYear()}`

    const slots: ScheduleSlot[] = SCHEDULE_DAY_OFFSETS.map((offset) => {
      const slotDate = new Date(monday)
      slotDate.setDate(monday.getDate() + offset)
      const dateKey = toLocalDateKey(slotDate)
      const meta = WEEKDAY_META[slotDate.getDay()]!
      return {
        dateKey,
        dayShort: meta.short,
        dayFull: meta.full,
        dateDisplay: `${pad2(slotDate.getDate())}.${pad2(slotDate.getMonth() + 1)}`,
        postType: meta.postType,
        isSaturday: meta.postType === 'interactive',
        isToday: dateKey === todayKey,
        isPast: dateKey < todayKey,
        defaultIso: combineLocalDateAndTimeToIso(dateKey, DEFAULT_PUBLISH_TIME) || '',
      }
    })

    weeks.push({ label, slots })
  }

  return weeks
}

export function getUpcomingSlots(posts: PostItem[], count = 6): Array<ScheduleSlot & { occupied: boolean }> {
  const occupiedKeys = new Set<string>()
  for (const post of posts) {
    const k = isoToLocalDateKey(post.scheduled_at)
    if (k) occupiedKeys.add(k)
  }

  const weeks = getScheduleWeeks(0, 4)
  const result: Array<ScheduleSlot & { occupied: boolean }> = []
  for (const week of weeks) {
    for (const slot of week.slots) {
      if (slot.isPast) continue
      result.push({
        ...slot,
        occupied: occupiedKeys.has(slot.dateKey),
      })
      if (result.length >= count) return result
    }
  }
  return result
}
