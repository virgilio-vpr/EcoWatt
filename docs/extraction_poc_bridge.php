<?php

declare(strict_types=1);

use App\Calculation\Contracts\ReportCalculationEngine;
use App\Calculation\Data\ExtractedInvoiceData;
use App\Invoices\InvoiceDocumentReader;
use App\Invoices\Ocr\InvoiceOcr;
use App\Invoices\Pdf\SmalotPdfTextParser;
use App\Invoices\Readers\EnelInvoiceReader;
use App\Invoices\Validation\InvoiceExtractionValidator;
use App\Models\CustomerProfile;
use App\Models\Distributor;
use App\Models\Invoice;
use App\Models\InvoiceItem;
use App\Models\Simulation;
use App\Models\Tariff;
use App\Models\User;
use Carbon\Carbon;
use Carbon\CarbonImmutable;
use Database\Seeders\RegulatoryParameterSeeder;
use Illuminate\Contracts\Console\Kernel;
use Illuminate\Database\Eloquent\Collection;
use Illuminate\Support\Facades\Artisan;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Log;
use Illuminate\Support\Str;
use Psr\Log\AbstractLogger;

ini_set('display_errors', '0');
ini_set('log_errors', '0');
$started = hrtime(true);
$backend = $argv[1];
$scratch = $argv[2];
foreach (['APP_ENV' => 'testing', 'DB_CONNECTION' => 'sqlite', 'DB_DATABASE' => ':memory:', 'DB_URL' => '',
    'CACHE_STORE' => 'array', 'QUEUE_CONNECTION' => 'sync', 'MAIL_MAILER' => 'array',
    'APP_CONFIG_CACHE' => $scratch.'/config.php', 'APP_SERVICES_CACHE' => $scratch.'/services.php',
    'APP_PACKAGES_CACHE' => $scratch.'/packages.php'] as $key => $value) {
    putenv($key.'='.$value);
    $_ENV[$key] = $value;
    $_SERVER[$key] = $value;
}
require $backend.'/vendor/autoload.php';

/** @return array<string, mixed> */
function normalizedInvoice(ExtractedInvoiceData $invoice): array
{
    $data = [];
    foreach ((array) $invoice as $key => $value) {
        $data[Str::snake($key)] = $key === 'items'
            ? array_map(static function ($item): array {
                $row = [];
                foreach ((array) $item as $field => $value) {
                    $row[Str::snake($field)] = $value;
                }

                return $row;
            }, $value)
            : $value;
    }

    return $data;
}

/** @param array<string, mixed> $data */
function validatedInvoice(array $data): ExtractedInvoiceData
{
    $invoice = ExtractedInvoiceData::fromArray($data);
    (new InvoiceExtractionValidator)->validate([$invoice]);
    if (! in_array($invoice->tariffModality, ['blue', 'green'], true) || ! in_array($invoice->subgroup, ['A4', 'AS'], true)) {
        throw new RuntimeException('Unsupported metadata');
    }
    $sum = '0.00';
    foreach ($invoice->items as $item) {
        $sum = bcadd($sum, $item->amount, 2);
        if (str_contains(strtoupper($item->sourceLabel ?? ''), 'DMCR')) {
            throw new RuntimeException('Technical measurement billed');
        }
    }
    $difference = bcsub($sum, $invoice->totalPaid, 2);
    if (bccomp($difference, '5.00', 2) > 0 || bccomp($difference, '-5.00', 2) < 0
        || array_intersect(['invoice_billing_total_mismatch', 'idle_demand_post_matching_unresolved'], $invoice->warnings) !== []) {
        throw new RuntimeException('Unresolved billing');
    }
    $slots = $invoice->tariffModality === 'blue' ? ['peak', 'off_peak'] : ['unique'];
    foreach (['contracted_demand' => $slots, 'measured_demand' => $slots, 'metered_demand' => ['peak', 'off_peak']] as $kind => $required) {
        foreach ($required as $slot) {
            $items = array_filter($invoice->items, static fn ($item): bool => $item->itemType === $kind && $item->timeSlot === $slot);
            if (count($items) !== 1) {
                throw new RuntimeException('Missing or ambiguous critical item');
            }
        }
    }

    return $invoice;
}

/** @param array<string, mixed> $data */
function financialSnapshot(array $data, int $distributorId): array
{
    $profile = new CustomerProfile(['distributor_id' => $distributorId]);
    $user = new User;
    $user->setRelation('profile', $profile);
    $invoice = new Invoice($data);
    $invoice->setRelation('items', new Collection(array_map(static fn (array $row): InvoiceItem => new InvoiceItem($row), $data['items'])));
    $simulation = new Simulation;
    $simulation->setRelation('user', $user);
    $simulation->setRelation('invoices', new Collection([$invoice]));

    return app(ReportCalculationEngine::class)->calculate($simulation)->calculatedAttributes;
}

try {
    $input = json_decode(stream_get_contents(STDIN), true, flags: JSON_THROW_ON_ERROR);
    $app = require $backend.'/bootstrap/app.php';
    $app->make(Kernel::class)->bootstrap();
    config(['database.default' => 'sqlite', 'database.connections' => ['sqlite' => [
        'driver' => 'sqlite', 'database' => ':memory:', 'prefix' => '', 'foreign_key_constraints' => true,
    ]], 'cache.default' => 'array', 'queue.default' => 'sync', 'mail.default' => 'array', 'performance.enabled' => false,
        'filesystems.disks.invoice_temp' => ['driver' => 'local', 'root' => $scratch.'/invoices', 'throw' => true],
        'ocr.lock_path' => $scratch.'/ocr.lock']);
    $collector = new class extends AbstractLogger
    {
        public array $stages = [];

        public function log($level, string|Stringable $message, array $context = []): void
        {
            if ((string) $message === 'performance_stage') {
                $this->stages[] = array_intersect_key($context, array_flip(['stage', 'duration_ms', 'cpu_ms',
                    'child_cpu_ms', 'php_peak_bytes', 'child_peak_rss_kib', 'outcome', 'method']));
            }
        }
    };
    Log::swap($collector);
    config(['performance.enabled' => true]);
    if (config('database.default') !== 'sqlite' || config('database.connections.sqlite.database') !== ':memory:') {
        throw new RuntimeException('Database isolation failed');
    }
    $mode = $input['mode'];
    if ($mode === 'text') {
        $text = app(SmalotPdfTextParser::class)->extract($input['path']);
        $result = ['status' => 'text', 'text' => $text];
    } elseif ($mode === 'ocr') {
        $result = ['status' => 'text', 'text' => app(InvoiceOcr::class)->extract($input['path'])];
    } elseif ($mode === 'current') {
        $invoice = app(InvoiceDocumentReader::class)->read(file_get_contents($input['path']), new EnelInvoiceReader);
        $result = ['status' => 'extracted', 'invoice' => normalizedInvoice(validatedInvoice(normalizedInvoice($invoice)))];
    } elseif ($mode === 'validate') {
        $result = ['status' => 'extracted', 'invoice' => normalizedInvoice(validatedInvoice($input['invoice']))];
    } elseif ($mode === 'financial') {
        validatedInvoice($input['reference']);
        validatedInvoice($input['invoice']);
        Carbon::setTestNow(Carbon::parse('2026-11-30 12:00:00', 'America/Sao_Paulo'));
        CarbonImmutable::setTestNow(Carbon::getTestNow());
        if (DB::connection()->getDriverName() !== 'sqlite' || DB::connection()->getDatabaseName() !== ':memory:') {
            throw new RuntimeException('Unsafe database');
        }
        Artisan::call('migrate', ['--force' => true, '--no-interaction' => true]);
        (new RegulatoryParameterSeeder)->run();
        $distributor = Distributor::query()->create(['name' => 'Synthetic PoC', 'state' => 'SP', 'parser_key' => 'enel', 'active' => true]);
        foreach (['A4', 'AS'] as $subgroup) {
            foreach (['blue', 'green'] as $modality) {
                $rates = [['demand', $modality === 'blue' ? 'peak' : 'unique', $modality === 'blue' ? '7.75100' : '8.52610'],
                    ['energy_tusd', 'peak', $modality === 'blue' ? '0.38755' : '1.55020'],
                    ['energy_tusd', 'off_peak', '0.07751'], ['energy_te', 'peak', '0.23253'], ['energy_te', 'off_peak', '0.23253']];
                if ($modality === 'blue') {
                    $rates[] = ['demand', 'off_peak', '6.20080'];
                }
                foreach ($rates as [$component, $slot, $rate]) {
                    Tariff::query()->create(['distributor_id' => $distributor->id, 'subgroup' => $subgroup,
                        'tariff_modality' => $modality, 'component' => $component, 'time_slot' => $slot, 'rate' => $rate,
                        'includes_taxes' => false, 'source' => 'manual', 'source_reference' => 'SYNTHETIC-POC',
                        'valid_from' => '2026-01-01', 'valid_to' => '2026-12-31']);
                }
            }
        }
        $result = ['status' => 'calculated', 'reference' => financialSnapshot($input['reference'], $distributor->id),
            'observed' => financialSnapshot($input['invoice'], $distributor->id), 'database' => 'sqlite_memory',
            'context' => 'fixed_synthetic_tariffs_and_existing_regulatory_seeder'];
    } else {
        throw new RuntimeException('Unknown mode');
    }
} catch (Throwable $exception) {
    $result = ['status' => 'rejected', 'exception_type' => class_basename($exception)];
}
$result['duration_ms'] = round((hrtime(true) - $started) / 1e6, 3);
$result['php_peak_bytes'] = memory_get_peak_usage(true);
$result['stages'] = $collector->stages ?? [];
echo json_encode($result, JSON_THROW_ON_ERROR | JSON_UNESCAPED_UNICODE);
