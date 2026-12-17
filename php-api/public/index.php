<?php
/**
 * PHP backend API (front controller).
 *
 *   GET  /api/ping     -> liveness of the PHP API only
 *   GET  /api/health   -> status of the PHP API and of the ML service
 *   GET  /api/schema   -> model input features (from the ML service)
 *   GET  /api/metrics  -> cross-validation results of the models
 *   POST /api/predict  -> prediction + explainable recommendations (novelty)
 */
require __DIR__ . '/../src/helpers.php';

send_cors_headers();

$method = $_SERVER['REQUEST_METHOD'] ?? 'GET';
$path = route_path($_SERVER['REQUEST_URI'] ?? '/');

if ($method === 'OPTIONS') {            // CORS pre-flight
    http_response_code(204);
    return;
}

$unavailable = ['error' => 'ML service is not reachable. Try again in a moment.'];

if ($path === '/ping' && $method === 'GET') {
    json_response(200, ['status' => 'ok', 'service' => 'php-api']);
    return;
}

if ($path === '/health' && $method === 'GET') {
    [$status, $body] = ml_request('GET', '/health');
    $ml = $status === 200 ? json_decode($body, true) : null;
    json_response($ml ? 200 : 503, [
        'status' => $ml ? 'ok' : 'degraded',
        'service' => 'php-api',
        'php_version' => PHP_VERSION,
        'ml_service' => $ml ?: 'unreachable',
    ]);
    return;
}

if ($path === '/schema' && $method === 'GET') {
    [$status, $body] = ml_request('GET', '/schema');
    $status === 0 ? json_response(503, $unavailable) : json_response($status, $body);
    return;
}

if ($path === '/metrics' && $method === 'GET') {
    $file = metrics_file();
    is_readable($file)
        ? json_response(200, file_get_contents($file))
        : json_response(404, ['error' => 'Model metrics file not found']);
    return;
}

if ($path === '/predict' && $method === 'POST') {
    $raw = file_get_contents('php://input');
    $problems = validate_prediction_body($raw);
    if ($problems) {
        json_response(400, ['error' => 'Invalid input values', 'details' => $problems]);
        return;
    }
    [$status, $body] = ml_request('POST', '/predict', $raw);
    $status === 0 ? json_response(503, $unavailable) : json_response($status, $body);
    return;
}

if (in_array($path, ['/health', '/schema', '/metrics', '/predict'], true)) {
    json_response(405, ['error' => 'Method not allowed']);
    return;
}

json_response(404, ['error' => 'Route not found', 'routes' => [
    'GET /api/health', 'GET /api/schema', 'GET /api/metrics', 'POST /api/predict',
]]);
