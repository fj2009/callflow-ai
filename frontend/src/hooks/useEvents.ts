import { useEffect, useState } from 'react';
import { openEvents } from '../lib/api';

export type LiveEvent = { type: string; call_id: string | null; payload: any; at: number };

export function useEvents(callId?: string) {
  const [events, setEvents] = useState<LiveEvent[]>([]);
  useEffect(() => {
    const close = openEvents((ev) => {
      setEvents((prev) => [...prev.slice(-400), { ...ev, at: Date.now() }]);
    }, callId);
    return close;
  }, [callId]);
  return events;
}
