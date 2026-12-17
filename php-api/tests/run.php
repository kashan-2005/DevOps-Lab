<?php
/** Small dependency-free unit tests for the PHP API helpers.  Run: php tests/run.php */
require __DIR__ . '/../src/helpers.php';

$failed = 0;
function check(string $name, bool $ok): void
{
    global $failed;
    echo ($ok ? 'PASS' : 'FAIL') . "  $name\n";
    if (!$ok) {
        $failed++;
    }
}

check('route: /api/predict', route_path('/api/predict') === '/predict');
check('route: trailing slash and query', route_path('/api/health/?x=1') === '/health');
check('route: without /api prefix', route_path('/schema') === '/schema');
check('route: root', route_path('/') === '/');

check('body: empty is rejected', validate_prediction_body('') !== []);
check('body: not JSON is rejected', validate_prediction_body('not-json') !== []);
check('body: JSON list is rejected', validate_prediction_body('[1,2]') !== []);
check('body: nested value is rejected', validate_prediction_body('{"age":{"a":1}}') !== []);
check('body: bad key is rejected', validate_prediction_body('{"age;drop":1}') !== []);
check('body: too large is rejected', validate_prediction_body('{"a":"' . str_repeat('x', 30000) . '"}') !== []);
check('body: valid object passes', validate_prediction_body('{"age":40,"gender":"Male","bmi":22.5}') === []);

putenv('ML_URL=http://ml:5000/');
check('ml url: trailing slash removed', ml_base_url() === 'http://ml:5000');
putenv('ML_URL=http://127.0.0.1:9');
check('ml request: unreachable gives status 0', ml_request('GET', '/health')[0] === 0);

echo $failed === 0 ? "\nAll tests passed\n" : "\n$failed test(s) failed\n";
exit($failed === 0 ? 0 : 1);
