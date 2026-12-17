<?php
/**
 * Helper functions for the PHP API gateway.
 * The PHP API is the public backend: it handles CORS, routing and input
 * checks, then forwards model work to the internal Python ML service.
 */

function ml_base_url(): string
{
    $url = getenv('ML_URL');
    return rtrim($url !== false && $url !== '' ? $url : 'http://127.0.0.1:5000', '/');
}

function send_cors_headers(): void
{
    $origin = getenv('CORS_ORIGIN');
    header('Access-Control-Allow-Origin: ' . ($origin !== false && $origin !== '' ? $origin : '*'));
    header('Access-Control-Allow-Methods: GET, POST, OPTIONS');
    header('Access-Control-Allow-Headers: Content-Type');
    header('X-Served-By: php-api');
}

function json_response(int $status, $body): void
{
    http_response_code($status);
    header('Content-Type: application/json; charset=utf-8');
    echo is_string($body) ? $body : json_encode($body, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
}

/** Normalise "/api/predict/" or "/predict" to "/predict". */
function route_path(string $uri): string
{
    $path = parse_url($uri, PHP_URL_PATH) ?: '/';
    $path = preg_replace('#^/api(?=/|$)#', '', $path);
    $path = '/' . trim($path, '/');
    return $path;
}

/**
 * Basic checks on the prediction request before it is sent to the model.
 * Returns a list of problems (empty list = valid).
 */
function validate_prediction_body(string $raw): array
{
    if (trim($raw) === '') {
        return ['Request body is empty'];
    }
    if (strlen($raw) > 20000) {
        return ['Request body is too large'];
    }
    $data = json_decode($raw, true);
    if (!is_array($data) || $data === [] || array_is_list($data)) {
        return ['Expected a JSON object with the model features'];
    }
    $problems = [];
    foreach ($data as $key => $value) {
        if (!is_string($key) || !preg_match('/^[a-z0-9_]{1,60}$/', $key)) {
            $problems[] = "Invalid feature name: $key";
        } elseif (!is_int($value) && !is_float($value) && !is_string($value)) {
            $problems[] = "$key: must be a number or text";
        }
    }
    return $problems;
}

/**
 * Call the Python ML service. Returns [statusCode, bodyString].
 * Status 0 means the service could not be reached.
 */
function ml_request(string $method, string $path, ?string $body = null): array
{
    $options = [
        'http' => [
            'method' => $method,
            'header' => "Content-Type: application/json\r\nAccept: application/json\r\n",
            'timeout' => 20,
            'ignore_errors' => true,   // keep the body of 4xx / 5xx answers
        ],
    ];
    if ($body !== null) {
        $options['http']['content'] = $body;
    }
    $result = @file_get_contents(ml_base_url() . $path, false, stream_context_create($options));
    if ($result === false) {
        return [0, ''];
    }
    $status = 502;
    foreach ($http_response_header ?? [] as $line) {
        if (preg_match('#^HTTP/\S+\s+(\d{3})#', $line, $m)) {
            $status = (int) $m[1];
        }
    }
    return [$status, $result];
}

function metrics_file(): string
{
    $path = getenv('METRICS_FILE');
    return $path !== false && $path !== '' ? $path : __DIR__ . '/../../docs/model_metrics.json';
}
