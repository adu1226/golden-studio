const http = require('http');
const fs = require('fs');
const path = require('path');

const PORT = Number(process.env.PORT) || 3000;
const ROOT = __dirname;
const DATA_FILE = path.join(ROOT, 'bookings.json');
const WHATSAPP_NUMBER = (process.env.WHATSAPP_NUMBER || '917350745098').replace(/\D/g, '');

function sendJson(res, status, data) {
  res.writeHead(status, {
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store',
    'X-Content-Type-Options': 'nosniff'
  });
  res.end(JSON.stringify(data));
}

function readBookings() {
  try {
    if (!fs.existsSync(DATA_FILE)) return [];
    const value = JSON.parse(fs.readFileSync(DATA_FILE, 'utf8'));
    return Array.isArray(value) ? value : [];
  } catch {
    return [];
  }
}

function readRequestBody(req) {
  return new Promise((resolve, reject) => {
    let body = '';
    req.on('data', chunk => {
      body += chunk;
      if (body.length > 100_000) reject(new Error('Request too large'));
    });
    req.on('end', () => {
      try { resolve(body ? JSON.parse(body) : {}); }
      catch { reject(new Error('Invalid JSON')); }
    });
    req.on('error', reject);
  });
}

const mimeTypes = {
  '.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8', '.json': 'application/json; charset=utf-8',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
  '.svg': 'image/svg+xml', '.ico': 'image/x-icon'
};

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, `http://${req.headers.host || 'localhost'}`);

  res.setHeader('X-Content-Type-Options', 'nosniff');
  res.setHeader('Referrer-Policy', 'strict-origin-when-cross-origin');

  if (url.pathname === '/api/health') {
    return sendJson(res, 200, { ok: true, service: 'Aditya Studio', time: new Date().toISOString() });
  }

  if (url.pathname === '/api/bookings' && req.method === 'POST') {
    try {
      const input = await readRequestBody(req);
      const name = String(input.name || '').trim();
      const email = String(input.email || '').trim();
      const phone = String(input.phone || '').trim();
      const address = String(input.address || '').trim();
      const event = String(input.event || '').trim();
      const date = String(input.date || '').trim();

      if (name.length < 2) return sendJson(res, 400, { ok: false, message: 'Please enter your name.' });
      if (!/^\S+@\S+\.\S+$/.test(email)) return sendJson(res, 400, { ok: false, message: 'Please enter a valid email.' });
      if (!/^\+?[0-9\s-]{7,15}$/.test(phone)) return sendJson(res, 400, { ok: false, message: 'Please enter a valid phone number.' });
      if (address.length < 5) return sendJson(res, 400, { ok: false, message: 'Please enter your address.' });
      if (!event || event === 'Select Event') return sendJson(res, 400, { ok: false, message: 'Please select an event.' });
      if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) return sendJson(res, 400, { ok: false, message: 'Please select a date.' });

      const shootDate = new Date(`${date}T00:00:00`);
      if (Number.isNaN(shootDate.getTime())) return sendJson(res, 400, { ok: false, message: 'Please select a valid date.' });

      const today = new Date();
      today.setHours(0, 0, 0, 0);
      if (shootDate < today) return sendJson(res, 400, { ok: false, message: 'Shoot date cannot be in the past.' });

      const bookings = readBookings();
      const booking = {
        id: `BK-${Date.now()}-${Math.random().toString(36).slice(2, 7).toUpperCase()}`,
        name, email, phone, address, event, date,
        message: String(input.message || '').trim(),
        createdAt: new Date().toISOString(),
        status: 'new'
      };
      bookings.push(booking);
      fs.writeFileSync(DATA_FILE, JSON.stringify(bookings, null, 2));

      const whatsappText = [
        '📸 *New Photography Booking*',
        `Booking ID: ${booking.id}`,
        `Name: ${name}`,
        `Phone: ${phone}`,
        `Email: ${email}`,
        `Address: ${address}`,
        `Event: ${event}`,
        `Shoot Date: ${date}`,
        `Message: ${booking.message || 'None'}`
      ].join('\n');

      return sendJson(res, 201, {
        ok: true,
        message: 'Booking received successfully!',
        bookingId: booking.id,
        whatsappUrl: `https://wa.me/${WHATSAPP_NUMBER}?text=${encodeURIComponent(whatsappText)}`
      });
    } catch (error) {
      const status = error.message === 'Invalid JSON' || error.message === 'Request too large' ? 400 : 500;
      return sendJson(res, status, { ok: false, message: error.message || 'Server error' });
    }
  }

  if (url.pathname === '/api/bookings' && req.method === 'GET') {
    return sendJson(res, 200, { ok: true, bookings: readBookings() });
  }

  if (req.method !== 'GET' && req.method !== 'HEAD') {
    return sendJson(res, 405, { ok: false, message: 'Method not allowed' });
  }

  let relativePath = decodeURIComponent(url.pathname);
  if (relativePath === '/') relativePath = '/goldi.html';
  const filePath = path.resolve(ROOT, `.${relativePath}`);
  if (!filePath.startsWith(ROOT + path.sep)) {
    if (filePath !== ROOT) return sendJson(res, 403, { ok: false, message: 'Forbidden' });
  }

  fs.stat(filePath, (err, stats) => {
    if (err || !stats.isFile()) {
      res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
      return res.end('404 - Page not found');
    }
    res.writeHead(200, {
      'Content-Type': mimeTypes[path.extname(filePath).toLowerCase()] || 'application/octet-stream',
      'Cache-Control': 'no-cache'
    });
    if (req.method === 'HEAD') return res.end();
    fs.createReadStream(filePath).pipe(res);
  });
});

server.listen(PORT, () => {
  console.log(`Aditya Studio running at http://localhost:${PORT}`);
  console.log(`Health check: http://localhost:${PORT}/api/health`);
});
