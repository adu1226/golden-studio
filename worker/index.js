export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (url.pathname === '/api/health') {
      return json(200, { ok: true, service: 'Golden Studio', time: new Date().toISOString() });
    }

    if (url.pathname === '/api/bookings' && request.method === 'POST') {
      try {
        const input = await request.json();
        const name = String(input.name || '').trim();
        const email = String(input.email || '').trim();
        const phone = String(input.phone || '').trim();
        const address = String(input.address || '').trim();
        const event = String(input.event || '').trim();
        const date = String(input.date || '').trim();
        const message = String(input.message || '').trim();
        const packageName = ['Essential', 'Signature', 'Heirloom'].includes(input.package) ? input.package : 'Essential';

        if (name.length < 2) return json(400, { ok: false, message: 'Please enter your name.' });
        if (!/^\S+@\S+\.\S+$/.test(email)) return json(400, { ok: false, message: 'Please enter a valid email.' });
        if (!/^\+?[0-9\s-]{7,15}$/.test(phone)) return json(400, { ok: false, message: 'Please enter a valid phone number.' });
        if (address.length < 5) return json(400, { ok: false, message: 'Please enter your address.' });
        if (!event || event === 'Select Event') return json(400, { ok: false, message: 'Please select an event.' });
        if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) return json(400, { ok: false, message: 'Please select a shoot date.' });

        const today = new Date().toISOString().slice(0, 10);
        if (date < today) return json(400, { ok: false, message: 'Shoot date cannot be in the past.' });

        const id = `BK-${Date.now()}-${crypto.randomUUID().slice(0, 6).toUpperCase()}`;
        await env.DB.prepare(`INSERT INTO bookings (id,name,email,phone,address,event,date,message,package,payment_status,created_at,status) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)`)
          .bind(id, name, email, phone, address, event, date, message, packageName, 'pending', new Date().toISOString(), 'waiting').run();

        const whatsappNumber = (env.WHATSAPP_NUMBER || '917350745098').replace(/\D/g, '');
        const text = [`📸 *New Photography Booking*`,`Booking ID: ${id}`,`Name: ${name}`,`Phone: ${phone}`,`Email: ${email}`,`Address: ${address}`,`Event: ${event}`,`Shoot Date: ${date}`,`Package: ${packageName}`,`Message: ${message || 'None'}`].join('\n');
        return json(201, { ok: true, message: 'Booking received successfully!', bookingId: id, whatsappUrl: `https://wa.me/${whatsappNumber}?text=${encodeURIComponent(text)}` });
      } catch (error) {
        return json(500, { ok: false, message: 'Database could not save the booking.' });
      }
    }

    if (url.pathname === '/api/bookings' && request.method === 'GET') {
      const password = request.headers.get('X-Admin-Password');
      if (password !== env.ADMIN_PASSWORD) return json(401, { ok: false, message: 'Admin authentication required.' });
      const result = await env.DB.prepare('SELECT id,name,email,phone,address,event,date,message,package,payment_status AS paymentStatus,created_at AS createdAt,status FROM bookings ORDER BY created_at DESC').all();
      const bookings = result.results || [];
      const totals = { total: bookings.length, waiting: bookings.filter(x => x.status === 'waiting').length, completed: bookings.filter(x => x.status === 'completed').length, cancelled: bookings.filter(x => x.status === 'cancelled').length };
      return json(200, { ok: true, totals, bookings });
    }

    const statusMatch = url.pathname.match(/^\/api\/bookings\/([^/]+)$/);
    if (statusMatch && ['PUT', 'DELETE'].includes(request.method)) {
      if (request.headers.get('X-Admin-Password') !== env.ADMIN_PASSWORD) return json(401, { ok: false, message: 'Admin authentication required.' });
      const id = decodeURIComponent(statusMatch[1]);
      if (request.method === 'DELETE') {
        await env.DB.prepare('DELETE FROM bookings WHERE id=?').bind(id).run();
        return json(200, { ok: true, message: 'Booking deleted.' });
      }
      const input = await request.json();
      const status = ['waiting', 'completed', 'cancelled'].includes(input.status) ? input.status : '';
      if (!status) return json(400, { ok: false, message: 'Invalid status.' });
      await env.DB.prepare('UPDATE bookings SET status=? WHERE id=?').bind(status, id).run();
      return json(200, { ok: true, message: 'Booking status updated.', status });
    }

    return json(404, { ok: false, message: 'Not found' });
  }
};

function json(status, data) {
  return new Response(JSON.stringify(data), { status, headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' } });
}
