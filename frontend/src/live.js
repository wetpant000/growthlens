// Refresh timing: fast while NSE is open (9:15–15:30 IST, Mon–Fri), slow when it's closed.
// Exchange holidays are not handled; on those days the fast refresh just returns the same data.

export function marketOpenNow() {
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat('en-GB', { timeZone: 'Asia/Kolkata', weekday: 'short', hour: '2-digit', minute: '2-digit', hour12: false })
      .formatToParts(new Date()).map((p) => [p.type, p.value]),
  )
  const mins = Number(parts.hour) * 60 + Number(parts.minute)
  return !['Sat', 'Sun'].includes(parts.weekday) && mins >= 9 * 60 + 15 && mins <= 15 * 60 + 30
}

// e.g. useApi(path, liveMs(15_000)) refreshes every 15 s when open, every 2 minutes when closed
export function liveMs(openMs = 15_000, closedMs = 120_000) {
  return marketOpenNow() ? openMs : closedMs
}

export function timeIST(d = new Date()) {
  return d.toLocaleTimeString('en-IN', { timeZone: 'Asia/Kolkata', hour: '2-digit', minute: '2-digit', second: '2-digit' })
}
