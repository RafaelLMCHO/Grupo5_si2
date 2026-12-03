/** Formato canónico de la web: dd/MM/yyyy en zona horaria Bolivia. */
export function formatBoliviaDate(value: string | null | undefined, withTime = false): string {
  if (!value) return '—';
  const date = new Date(value.includes('T') ? value : value.replace(' ', 'T'));
  if (Number.isNaN(date.getTime())) return '—';
  return new Intl.DateTimeFormat('es-BO', { timeZone: 'America/La_Paz', day: '2-digit', month: '2-digit', year: 'numeric', ...(withTime ? { hour: '2-digit', minute: '2-digit' } : {}) }).format(date);
}

/** Fecha sin hora (yyyy-MM-dd) a dd/MM/yyyy, sin conversión de zona horaria (evita el desfase de un día). */
export function formatDateOnly(value: string | null | undefined): string {
  if (!value) return '—';
  const [anio, mes, dia] = value.substring(0, 10).split('-');
  return anio && mes && dia ? `${dia}/${mes}/${anio}` : '—';
}

/** Fecha de hoy en Bolivia como yyyy-MM-dd (para el atributo max de los inputs de fecha). */
export function todayBoliviaIso(): string {
  const partes = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/La_Paz', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date());
  return partes;
}
