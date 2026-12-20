<?php
declare(strict_types=1);

umask(0077);
header('X-Content-Type-Options: nosniff');
header('Referrer-Policy: no-referrer');
header('Cache-Control: no-store');
header("Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; media-src 'self' blob:; connect-src 'self'; frame-src https://www.youtube-nocookie.com; base-uri 'self'; form-action 'self'; frame-ancestors 'none'");

function respond(int $status, array $payload): void {
    http_response_code($status);
    header('Content-Type: application/json; charset=utf-8');
    echo json_encode($payload);
    exit;
}

function local_only(): void {
    $remote = $_SERVER['REMOTE_ADDR'] ?? '';
    if (!in_array($remote, ['127.0.0.1', '::1'], true)) {
        respond(403, ['error' => 'This demo accepts local connections only.']);
    }
}

function configured_storage(): string {
    $settingsPath = __DIR__ . '/data/settings.json';
    $settings = is_file($settingsPath) ? json_decode((string) file_get_contents($settingsPath), true) : [];
    $configured = is_array($settings) ? ($settings['storage_dir'] ?? (__DIR__ . '/data')) : (__DIR__ . '/data');
    $storage = realpath((string) $configured);
    if ($storage === false || !is_dir($storage)) {
        respond(500, ['error' => 'Configured storage directory is unavailable.']);
    }
    return $storage;
}

function session_directory(string $sessionId): string {
    if (!preg_match('/^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i', $sessionId)) {
        respond(400, ['error' => 'Invalid session identifier.']);
    }
    $path = configured_storage() . '/sessions/' . $sessionId;
    $resolved = realpath($path);
    if ($resolved === false || !is_dir($resolved) || dirname($resolved) !== realpath(configured_storage() . '/sessions')) {
        respond(404, ['error' => 'Session not found.']);
    }
    return $resolved;
}

function session_event_count(string $sessionId, string $eventType): int {
    $path = __DIR__ . '/data/consent_records.json';
    if (!is_file($path)) {
        return 0;
    }
    $handle = fopen($path, 'rb');
    if ($handle === false || !flock($handle, LOCK_SH)) {
        if (is_resource($handle)) {
            fclose($handle);
        }
        respond(500, ['error' => 'Could not read local consent records.']);
    }
    $contents = stream_get_contents($handle);
    flock($handle, LOCK_UN);
    fclose($handle);
    $records = json_decode($contents === false ? '' : $contents, true);
    if (!is_array($records) || array_values($records) !== $records) {
        respond(500, ['error' => 'Consent-record file is not a valid JSON array.']);
    }
    $count = 0;
    foreach ($records as $record) {
        if (is_array($record) && ($record['session_id'] ?? '') === $sessionId &&
            ($record['type'] ?? '') === $eventType) {
            $count++;
        }
    }
    return $count;
}

function append_consent_record(array $record): bool {
    $path = __DIR__ . '/data/consent_records.json';
    $directory = dirname($path);
    if (!is_dir($directory) && !mkdir($directory, 0700, true) && !is_dir($directory)) {
        return false;
    }
    $handle = fopen($path, 'c+');
    if ($handle === false || !flock($handle, LOCK_EX)) {
        if (is_resource($handle)) {
            fclose($handle);
        }
        return false;
    }
    $contents = stream_get_contents($handle);
    $records = $contents === '' ? [] : json_decode($contents, true);
    if (!is_array($records) || ($contents !== '' && array_values($records) !== $records)) {
        flock($handle, LOCK_UN);
        fclose($handle);
        return false;
    }
    $records[] = $record;
    rewind($handle);
    $written = ftruncate($handle, 0) && fwrite($handle, json_encode($records, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES)) !== false;
    fflush($handle);
    flock($handle, LOCK_UN);
    fclose($handle);
    chmod($path, 0600);
    return $written;
}

$templateIds = ['youtube-style', 'birthday', 'secret-message', 'social-media', 'ai-chat'];
$path = parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH);
$decodedPath = rawurldecode(is_string($path) ? $path : '/');
if (preg_match('#^/(data|captured_imgs|reports|logs|modules|tests)(/|$)#', $decodedPath)) {
    respond(404, ['error' => 'This local path is not publicly served.']);
}
if ($path === '/health') {
    local_only();
    respond(200, ['status' => 'ok', 'scope' => 'loopback-only']);
}

if (in_array($path, ['/api/config', '/api/event', '/api/capture'], true)) {
    local_only();
    $method = $_SERVER['REQUEST_METHOD'] ?? '';
    if ($path === '/api/config') {
        if ($method !== 'GET') {
            respond(405, ['error' => 'GET required.']);
        }
        parse_str((string) (parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_QUERY) ?? ''), $query);
        $sessionId = (string) ($query['session'] ?? '');
        $directory = session_directory($sessionId);
        $manifestPath = $directory . '/session.json';
        $manifest = is_file($manifestPath) ? json_decode((string) file_get_contents($manifestPath), true) : null;
        if (!is_array($manifest)) {
            respond(404, ['error' => 'Session not found.']);
        }
        respond(200, [
            'template' => $manifest['template'] ?? '',
            'options' => is_array($manifest['options'] ?? null) ? $manifest['options'] : [],
        ]);
    }
    if ($method !== 'POST') {
        respond(405, ['error' => 'POST required.']);
    }
    $raw = file_get_contents('php://input');
    if ($raw === false || strlen($raw) > 5 * 1024 * 1024) {
        respond(413, ['error' => 'Request is too large.']);
    }
    $input = json_decode($raw, true);
    if (!is_array($input)) {
        respond(400, ['error' => 'Invalid JSON body.']);
    }
    $template = $input['template'] ?? '';
    if (!in_array($template, $templateIds, true)) {
        respond(400, ['error' => 'Unknown demo template.']);
    }
    $sessionId = (string) ($input['session'] ?? '');
    $directory = session_directory($sessionId);
    $manifestPath = $directory . '/session.json';
    $manifest = is_file($manifestPath) ? json_decode((string) file_get_contents($manifestPath), true) : null;
    if (!is_array($manifest) || ($manifest['template'] ?? '') !== $template) {
        respond(403, ['error' => 'Session and template do not match.']);
    }

    if ($path === '/api/event') {
        $allowedEvents = [
            'visit', 'camera_consent_approved', 'camera_consent_denied',
            'camera_permission_granted', 'camera_permission_denied', 'capture_saved',
            'camera_unavailable', 'capture_approved', 'browser_info_consent', 'screen_info_consent',
        ];
        $eventType = $input['type'] ?? '';
        if (!in_array($eventType, $allowedEvents, true)) {
            respond(400, ['error' => 'Unsupported event.']);
        }
        if ($eventType === 'camera_permission_granted' &&
            session_event_count($sessionId, 'camera_consent_approved') < 1) {
            respond(409, ['error' => 'Explicit camera consent must be recorded first.']);
        }
        if ($eventType === 'capture_approved' &&
            (session_event_count($sessionId, 'camera_consent_approved') < 1 ||
             session_event_count($sessionId, 'camera_permission_granted') < 1)) {
            respond(409, ['error' => 'Camera consent and browser permission are required before approving a capture.']);
        }
        $record = [
            'timestamp' => gmdate('c'),
            'session_id' => $sessionId,
            'template' => $template,
            'type' => $eventType,
        ];
        if (!append_consent_record($record)) {
            respond(500, ['error' => 'Could not save local consent record.']);
        }
        respond(200, ['saved' => true]);
    }

    if (session_event_count($sessionId, 'camera_consent_approved') < 1 ||
        session_event_count($sessionId, 'camera_permission_granted') < 1 ||
        session_event_count($sessionId, 'capture_approved') <= session_event_count($sessionId, 'capture_saved')) {
        respond(403, ['error' => 'Explicit consent, browser permission, and capture approval are required before saving an image.']);
    }
    $image = $input['image'] ?? '';
    if (!is_string($image) || !preg_match('/^data:image\/jpeg;base64,([A-Za-z0-9+\/=]+)$/', $image, $match)) {
        respond(400, ['error' => 'A JPEG image is required.']);
    }
    $bytes = base64_decode($match[1], true);
    if ($bytes === false || strlen($bytes) < 4 || strlen($bytes) > 3 * 1024 * 1024 ||
        substr($bytes, 0, 2) !== "\xFF\xD8" || substr($bytes, -2) !== "\xFF\xD9") {
        respond(400, ['error' => 'Invalid or oversized JPEG image.']);
    }
    $captureDirectory = __DIR__ . '/captured_imgs';
    if (!is_dir($captureDirectory) && !mkdir($captureDirectory, 0700, true) && !is_dir($captureDirectory)) {
        respond(500, ['error' => 'Could not create local capture directory.']);
    }
    chmod($captureDirectory, 0700);
    $filename = 'cam_' . gmdate('Ymd_His') . '_' . bin2hex(random_bytes(4)) . '.jpg';
    if (file_put_contents($captureDirectory . '/' . $filename, $bytes, LOCK_EX) === false) {
        respond(500, ['error' => 'Could not save approved capture.']);
    }
    $record = [
        'timestamp' => gmdate('c'),
        'session_id' => $sessionId,
        'template' => $template,
        'type' => 'capture_saved',
        'capture_file' => $filename,
    ];
    if (!append_consent_record($record)) {
        unlink($captureDirectory . '/' . $filename);
        respond(500, ['error' => 'Consent record could not be saved; image was removed.']);
    }
    respond(200, ['saved' => true, 'filename' => $filename]);
}

return false;
?>
