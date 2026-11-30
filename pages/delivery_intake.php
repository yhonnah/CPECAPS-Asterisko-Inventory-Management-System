<?php
require_once __DIR__ . '/../config/db.php';
require_once __DIR__ . '/../includes/authguard.php';
requireLogin();

$username = $_SESSION['username'];
$role = $_SESSION['role'];
$message = '';
$messageType = '';

// Handle AJAX Image Upload
if (isset($_FILES['invoice_image']) && $_SERVER['REQUEST_METHOD'] === 'POST') {
    validateCsrfToken();
    header('Content-Type: application/json');
    $file = $_FILES['invoice_image'];
    if (($file['error'] ?? UPLOAD_ERR_OK) !== UPLOAD_ERR_OK) {
        echo json_encode(['success' => false, 'error' => 'Upload failed or file exceeded server limit.']);
        exit;
    }

    $mimeToExt = [
        'image/jpeg' => 'jpg',
        'image/png' => 'png',
        'image/webp' => 'webp',
        'image/gif' => 'gif',
    ];
    $detectedMime = $file['type'] ?? '';
    if (function_exists('finfo_open') && is_uploaded_file($file['tmp_name'])) {
        $finfo = finfo_open(FILEINFO_MIME_TYPE);
        if ($finfo) {
            $detectedMime = finfo_file($finfo, $file['tmp_name']) ?: $detectedMime;
            finfo_close($finfo);
        }
    }

    if (!isset($mimeToExt[$detectedMime])) {
        require_once __DIR__ . '/../includes/diagnostics.php';
        logDiagnosticEvent('ERR-OCR-415', 'Delivery/Upload', 'Rejected invalid upload MIME type: ' . $detectedMime);
        echo json_encode(['success' => false, 'error' => 'Unsupported image format. Upload JPG, PNG, or WEBP.']);
        exit;
    }

    $ext = $mimeToExt[$detectedMime];
    $filename = 'inv_' . date('Ymd_His') . '_' . bin2hex(random_bytes(4)) . '.' . $ext;
    $targetDir = dirname(__DIR__) . '/uploads/invoices/';
    if (!is_dir($targetDir)) {
        @mkdir($targetDir, 0755, true);
    }
    if (!is_dir($targetDir) || !is_writable($targetDir)) {
        $targetDir = sys_get_temp_dir() . '/asterisko_uploads/';
        if (!is_dir($targetDir)) {
            @mkdir($targetDir, 0755, true);
        }
    }
    $targetPath = $targetDir . $filename;

    if (move_uploaded_file($file['tmp_name'], $targetPath)) {
        echo json_encode([
            'success' => true,
            'image_path' => 'uploads/invoices/' . $filename,
            'filename' => $filename
        ]);
    } else {
        echo json_encode(['success' => false, 'error' => 'Failed to save uploaded image.']);
    }
    exit;
}

// Handle Save Draft or Confirm Delivery
if ($_SERVER['REQUEST_METHOD'] === 'POST' && isset($_POST['action'])) {
    validateCsrfToken();
    $action = $_POST['action'];

    if ($action === 'save_draft' || $action === 'confirm_delivery') {
        $draft_id = (int)($_POST['draft_id'] ?? 0);
        $supplier_id = !empty($_POST['supplier_id']) ? (int)$_POST['supplier_id'] : null;
        $supplier_name_raw = trim($_POST['supplier_name_raw'] ?? '');
        $invoice_number = trim($_POST['invoice_number'] ?? '');
        $invoice_date = !empty($_POST['invoice_date']) ? $_POST['invoice_date'] : date('Y-m-d');
        $image_path = trim($_POST['image_path'] ?? '');
        $itemsJson = $_POST['items_json'] ?? '[]';
        $items = json_decode($itemsJson, true) ?: [];

        try {
            $pdo->beginTransaction();

            if ($draft_id > 0) {
                $stmt = $pdo->prepare("
                    UPDATE invoice_drafts 
                    SET supplier_id = ?, supplier_name_raw = ?, invoice_number = ?, invoice_date = ?, image_path = ?, extracted_data_json = ?
                    WHERE id = ?
                ");
                $stmt->execute([$supplier_id, $supplier_name_raw, $invoice_number, $invoice_date, $image_path, $itemsJson, $draft_id]);
            } else {
                $stmt = $pdo->prepare("
                    INSERT INTO invoice_drafts (supplier_id, supplier_name_raw, invoice_number, invoice_date, image_path, status, extracted_data_json, created_by)
                    VALUES (?, ?, ?, ?, ?, 'draft_pending_review', ?, ?)
                ");
                $stmt->execute([$supplier_id, $supplier_name_raw, $invoice_number, $invoice_date, $image_path, $itemsJson, $username]);
                $draft_id = (int)$pdo->lastInsertId();
            }

            if ($action === 'confirm_delivery') {
                if (empty($items)) {
                    throw new Exception("Cannot confirm delivery with zero items.");
                }

                $selectItemStmt = $pdo->prepare("SELECT id, name, quantity, unit, unit_cost FROM stock_items WHERE id = ? FOR UPDATE");
                $updateStockStmt = $pdo->prepare("UPDATE stock_items SET quantity = ? WHERE id = ?");
                $auditStmt = $pdo->prepare("
                    INSERT INTO audit_logs (item_id, previous_value, new_value, change_type, reason, acting_user)
                    VALUES (?, ?, ?, 'delivery', ?, ?)
                ");
                $mappingStmt = $pdo->prepare("
                    INSERT INTO supplier_mappings (supplier_id, internal_item_id, supplier_item_id, supplier_item_name)
                    VALUES (?, ?, ?, ?)
                    ON DUPLICATE KEY UPDATE internal_item_id = VALUES(internal_item_id), supplier_item_name = VALUES(supplier_item_name)
                ");

                foreach ($items as $entry) {
                    $internal_id = (int)($entry['internal_item_id'] ?? 0);
                    $qtyReceived = round((float)($entry['quantity'] ?? 0), 4);
                    $rawDesc = trim($entry['description'] ?? '');
                    $saveMapping = !empty($entry['save_mapping']) && $supplier_id && $rawDesc !== '';

                    if ($internal_id <= 0 || $qtyReceived <= 0) {
                        continue;
                    }

                    $selectItemStmt->execute([$internal_id]);
                    $currItem = $selectItemStmt->fetch(PDO::FETCH_ASSOC);
                    if (!$currItem) {
                        continue;
                    }

                    $prevQty = (float)$currItem['quantity'];
                    $newQty = round($prevQty + $qtyReceived, 4);

                    $updateStockStmt->execute([$newQty, $internal_id]);

                    $auditReason = "Delivery received via invoice #{$invoice_number}";
                    $auditStmt->execute([$internal_id, $prevQty, $newQty, $auditReason, $username]);

                    if ($saveMapping) {
                        $supplierItemId = trim($entry['supplier_item_id'] ?? $rawDesc);
                        $mappingStmt->execute([$supplier_id, $internal_id, $supplierItemId, $rawDesc]);
                    }
                }

                $confirmStmt = $pdo->prepare("
                    UPDATE invoice_drafts 
                    SET status = 'confirmed', confirmed_by = ?, confirmed_at = NOW() 
                    WHERE id = ?
                ");
                $confirmStmt->execute([$username, $draft_id]);

                $pdo->commit();
                $message = "Delivery confirmed! Stock levels updated and audit trail logged successfully.";
                $messageType = 'success';
            } else {
                $pdo->commit();
                $message = "Invoice draft saved as pending review. You can return and confirm it later.";
                $messageType = 'success';
            }
        } catch (Exception $e) {
            if ($pdo->inTransaction()) {
                $pdo->rollBack();
            }
            $message = "Error: " . $e->getMessage();
            $messageType = 'error';
        }
    } elseif ($action === 'discard_draft') {
        $draft_id = (int)($_POST['draft_id'] ?? 0);
        if ($draft_id > 0) {
            $stmt = $pdo->prepare("UPDATE invoice_drafts SET status = 'discarded' WHERE id = ?");
            $stmt->execute([$draft_id]);
            $message = "Draft discarded.";
            $messageType = 'success';
        }
    }
}

// Fetch active suppliers & stock items
$suppliers = $pdo->query("SELECT id, NAME, NAME AS name FROM suppliers WHERE is_active = 1 ORDER BY NAME")->fetchAll(PDO::FETCH_ASSOC);
$stockItems = $pdo->query("SELECT id, NAME, NAME AS name, category, unit, quantity, supplier_id FROM stock_items WHERE is_active = 1 ORDER BY category, NAME")->fetchAll(PDO::FETCH_ASSOC);

// Fetch mappings
$mappings = $pdo->query("
    SELECT sm.supplier_id, sm.supplier_item_id, sm.internal_item_id, si.NAME AS item_name
    FROM supplier_mappings sm
    JOIN stock_items si ON si.id = sm.internal_item_id
")->fetchAll(PDO::FETCH_ASSOC);

// Consolidated Counts for Metric Cards (Single Aggregated SELECT over cloud SSL)
$delMetrics = $pdo->query("
    SELECT 
        COUNT(CASE WHEN status = 'confirmed' THEN 1 END) AS total_confirmed,
        COUNT(CASE WHEN status = 'draft_pending_review' THEN 1 END) AS pending_review,
        COUNT(CASE WHEN status = 'confirmed' AND DATE(confirmed_at) = CURDATE() THEN 1 END) AS confirmed_today
    FROM invoice_drafts
")->fetch(PDO::FETCH_ASSOC);
$totalDeliveriesCount = (int)($delMetrics['total_confirmed'] ?? 0);
$pendingReviewCount = (int)($delMetrics['pending_review'] ?? 0);
$confirmedTodayCount = (int)($delMetrics['confirmed_today'] ?? 0);

// Fetch all deliveries for directory table (Canva Slide 5)
$allDeliveries = $pdo->query("
    SELECT d.*, s.NAME AS supplier_name
    FROM invoice_drafts d
    LEFT JOIN suppliers s ON s.id = d.supplier_id
    WHERE d.status != 'discarded'
    ORDER BY d.created_at DESC
    LIMIT 20
")->fetchAll(PDO::FETCH_ASSOC);

$activePage = 'deliveries';
$pageTitle = 'Deliveries & Intake - Asterisko Inventory';
?>
<!DOCTYPE html>
<html lang="en">
<head>
    <?php require_once __DIR__ . '/../includes/head.php'; ?>
    <script src="https://cdn.jsdelivr.net/npm/tesseract.js@5/dist/tesseract.min.js"></script>
    <script src="https://unpkg.com/html5-qrcode@2.3.8/html5-qrcode.min.js"></script>
</head>
<body class="bg-[#F4F7FB] dark:bg-[#071526] text-slate-800 dark:text-slate-100 min-h-screen">

    <!-- Left Sidebar -->
    <?php require_once __DIR__ . '/../includes/sidebar.php'; ?>

    <!-- Main Content Wrapper -->
    <div class="lg:pl-64 flex flex-col min-h-screen">
        
        <!-- Topbar -->
        <?php require_once __DIR__ . '/../includes/topbar.php'; ?>

        <!-- Canvas Body -->
        <main class="flex-1 p-4 sm:p-6 lg:p-8 space-y-6 max-w-7xl w-full mx-auto">

            <!-- Title & Top Action (Canva Slide 5 Spec) -->
            <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
                <div>
                    <h1 class="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white tracking-tight">Deliveries</h1>
                    <p class="text-sm text-slate-500 dark:text-slate-400 mt-1">Log and confirm incoming stock deliveries.</p>
                </div>
                <button onclick="scrollToScanner()" class="btn-primary inline-flex items-center justify-center gap-2 min-h-[46px] px-6 py-3 rounded-xl text-sm font-bold shadow-md whitespace-nowrap shrink-0">
                    <svg class="w-4 h-4 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"/></svg>
                    <span>Add Delivery</span>
                </button>
            </div>

            <!-- Messages Feedback -->
            <?php if ($message): ?>
                <div class="p-4 rounded-xl text-sm font-medium flex items-center gap-2 <?= $messageType === 'success' ? 'bg-emerald-50 dark:bg-emerald-950/40 text-emerald-800 dark:text-emerald-200 border border-emerald-300 dark:border-emerald-800' : 'bg-rose-50 dark:bg-rose-950/40 text-rose-800 dark:text-rose-200 border border-rose-300 dark:border-rose-800' ?>">
                    <svg class="w-5 h-5 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="<?= $messageType === 'success' ? 'M5 13l4 4L19 7' : 'M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z' ?>"/></svg>
                    <span><?= htmlspecialchars($message) ?></span>
                </div>
            <?php endif; ?>

            <!-- 3 Metric Cards (Compact) -->
            <div class="grid grid-cols-1 sm:grid-cols-3 gap-4 sm:gap-6">
                <div class="stat-card p-5" style="--stat-accent: #0C2340;">
                    <span class="text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider">Confirmed</span>
                    <div class="mt-2">
                        <span class="text-3xl font-extrabold text-slate-900 dark:text-white tracking-tight"><?= sprintf('%02d', $totalDeliveriesCount) ?></span>
                    </div>
                </div>

                <div class="stat-card p-5" style="--stat-accent: #F28C28;">
                    <span class="text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider">Pending</span>
                    <div class="mt-2">
                        <span class="text-3xl font-extrabold text-[#F28C28] tracking-tight"><?= sprintf('%02d', $pendingReviewCount) ?></span>
                    </div>
                </div>

                <div class="stat-card p-5" style="--stat-accent: #10B981;">
                    <span class="text-xs font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider">Today</span>
                    <div class="mt-2">
                        <span class="text-3xl font-extrabold text-emerald-600 dark:text-emerald-400 tracking-tight"><?= sprintf('%02d', $confirmedTodayCount) ?></span>
                    </div>
                </div>
            </div>

            <!-- Recent Deliveries Directory Table -->
            <div class="bg-white dark:bg-[#0C2340] rounded-2xl shadow-sm border border-slate-200/80 dark:border-[#15345C] overflow-hidden">
                <div class="p-5 border-b border-slate-200 dark:border-[#15345C] flex flex-col sm:flex-row justify-between items-center gap-3">
                    <h2 class="font-bold text-base text-slate-900 dark:text-white">Recent Deliveries</h2>
                    <div class="flex items-center gap-2 w-full sm:w-auto">
                        <input type="text" id="delivery-search" placeholder="Search supplier or invoice..." 
                               class="h-11 !py-2.5 !px-3.5 text-xs sm:text-sm rounded-xl border border-slate-200 dark:border-[#173863] bg-slate-50 dark:bg-[#07172C] w-full sm:w-56 focus:outline-none focus:border-[#F28C28]">
                    </div>
                </div>

                <div class="overflow-x-auto">
                    <table class="w-full text-xs text-left" id="deliveries-table">
                        <thead>
                            <tr>
                                <th>Delivery ID</th>
                                <th>Supplier</th>
                                <th>Date</th>
                                <th>Items</th>
                                <th>Status</th>
                                <th class="text-right">Action</th>
                            </tr>
                        </thead>
                        <tbody>
                            <?php if (count($allDeliveries) === 0): ?>
                                <tr>
                                    <td colspan="6" class="text-center py-8 text-slate-400">No delivery intake records found yet. Scan an invoice below to start.</td>
                                </tr>
                            <?php else: ?>
                                <?php foreach ($allDeliveries as $del): 
                                    $itemCount = count(json_decode($del['extracted_data_json'] ?? '[]', true) ?: []);
                                    $isPending = ($del['status'] === 'draft_pending_review');
                                ?>
                                <tr>
                                    <td class="font-mono font-bold text-slate-800 dark:text-slate-200">
                                        DEL-<?= sprintf('%04d', $del['id']) ?>
                                    </td>
                                    <td class="font-semibold text-slate-900 dark:text-white">
                                        <?= htmlspecialchars($del['supplier_name'] ?? $del['supplier_name_raw'] ?? 'Unknown Supplier') ?>
                                        <?php if (!empty($del['invoice_number'])): ?>
                                            <span class="block text-[10px] text-slate-400">Inv: #<?= htmlspecialchars($del['invoice_number']) ?></span>
                                        <?php endif; ?>
                                    </td>
                                    <td class="text-slate-500 whitespace-nowrap">
                                        <?= htmlspecialchars($del['invoice_date'] ?? substr($del['created_at'], 0, 10)) ?>
                                    </td>
                                    <td class="font-mono font-bold">
                                        <?= $itemCount ?> <?= $itemCount === 1 ? 'item' : 'items' ?>
                                    </td>
                                    <td>
                                        <?php if ($isPending): ?>
                                            <span class="badge-pending">Pending</span>
                                        <?php else: ?>
                                            <span class="badge-confirmed">Confirmed</span>
                                        <?php endif; ?>
                                    </td>
                                    <td class="text-right">
                                        <?php if ($isPending): ?>
                                            <button type="button" onclick='loadDraftForReview(<?= json_encode($del) ?>)' class="btn-link text-[#F28C28] hover:text-[#E07B18] hover:bg-orange-50 dark:hover:bg-[#132E52] font-bold text-xs sm:text-sm inline-flex items-center gap-1 whitespace-nowrap shrink-0">
                                                Review <span aria-hidden="true">&rarr;</span>
                                            </button>
                                        <?php else: ?>
                                            <button type="button" onclick='loadDraftForReview(<?= json_encode($del) ?>)' class="btn-link text-slate-500 hover:text-slate-800 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-[#132E52] font-semibold text-xs sm:text-sm inline-flex items-center gap-1 whitespace-nowrap shrink-0">
                                                View <span aria-hidden="true">&rarr;</span>
                                            </button>
                                        <?php endif; ?>
                                    </td>
                                </tr>
                                <?php endforeach; ?>
                            <?php endif; ?>
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- OCR Invoice Intake Scanner Workbench -->
            <div id="scanner-section" class="bg-white dark:bg-[#0C2340] rounded-2xl shadow-sm border border-slate-200/80 dark:border-[#15345C] p-6 space-y-6">
                <div class="border-b border-slate-200 dark:border-[#15345C] pb-4 flex flex-col sm:flex-row justify-between sm:items-center gap-2">
                    <h2 class="text-lg font-bold text-slate-900 dark:text-white flex items-center gap-2">
                        <svg class="w-5 h-5 text-[#F28C28]" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 9a2 2 0 012-2h.93a2 2 0 001.664-.89l.812-1.22A2 2 0 0110.07 4h3.86a2 2 0 011.664.89l.812 1.22A2 2 0 0018.07 7H19a2 2 0 012 2v9a2 2 0 01-2 2H5a2 2 0 01-2-2V9z"/><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 13a3 3 0 11-6 0 3 3 0 016 0z"/></svg>
                        <span>New Delivery &amp; Invoice Scan</span>
                    </h2>
                    <span class="text-xs text-slate-400">Upload an invoice photo or add rows manually</span>
                </div>

                <!-- Scanner Mode Tabs & Workbench -->
                <div class="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
                    <div class="lg:col-span-5 space-y-4">
                        <!-- Mode Selector Tabs -->
                        <div class="flex items-center gap-2 p-1 bg-slate-100 dark:bg-[#07172C] rounded-xl border border-slate-200 dark:border-[#173863]">
                            <button type="button" id="tab-btn-ocr" onclick="switchIntakeMode('ocr')" class="flex-1 py-2.5 px-3 rounded-lg text-xs font-bold transition-all bg-[#F28C28] text-white shadow-sm inline-flex items-center justify-center gap-1.5">
                                <span>📄</span>
                                <span>Invoice OCR</span>
                            </button>
                            <button type="button" id="tab-btn-cam" onclick="switchIntakeMode('camera')" class="flex-1 py-2.5 px-3 rounded-lg text-xs font-bold transition-all text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white inline-flex items-center justify-center gap-1.5">
                                <span>📷</span>
                                <span>Camera Barcode</span>
                            </button>
                        </div>

                        <!-- Panel A: OCR File Upload -->
                        <div id="mode-ocr-box" class="space-y-4">
                            <div class="border-2 border-dashed border-slate-300 dark:border-[#1C3E69] rounded-2xl p-6 text-center hover:border-[#F28C28] transition-colors cursor-pointer bg-slate-50 dark:bg-[#07172C]" onclick="document.getElementById('file-input').click()">
                                <input type="file" id="file-input" accept="image/*" class="hidden">
                                <div class="w-12 h-12 rounded-2xl bg-[#F28C28]/15 text-[#F28C28] flex items-center justify-center mx-auto mb-3">
                                    <svg class="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16l4.586-4.586a2 2 0 012.828 0L16 16m-2-2l1.586-1.586a2 2 0 012.828 0L20 14m-6-6h.01M6 20h12a2 2 0 002-2V6a2 2 0 00-2-2H6a2 2 0 00-2 2v12a2 2 0 002 2z"/></svg>
                                </div>
                                <span class="font-bold text-sm text-slate-800 dark:text-white block">Click to upload invoice image</span>
                                <span class="text-xs text-slate-400 mt-1 block">Supports JPG, PNG, WEBP</span>
                            </div>

                            <!-- Preview & OCR Progress -->
                            <div id="preview-box" class="hidden space-y-3">
                                <img id="image-preview" src="" alt="Invoice Preview" class="w-full max-h-56 object-contain rounded-xl border border-slate-200 dark:border-[#173863] bg-black/5">
                                <div id="ocr-progress-box" class="hidden space-y-1.5">
                                    <div class="flex justify-between text-xs text-slate-500 font-semibold">
                                        <span id="ocr-status-text">Processing text...</span>
                                        <span id="ocr-pct">0%</span>
                                    </div>
                                    <div class="w-full h-2 rounded-full bg-slate-200 dark:bg-[#132E52] overflow-hidden">
                                        <div id="ocr-bar" class="h-full bg-[#F28C28] transition-all duration-200" style="width: 0%"></div>
                                    </div>
                                </div>
                            </div>
                        </div>

                        <!-- Panel B: Live Tablet Camera Barcode Scanner -->
                        <div id="mode-camera-box" class="hidden space-y-3">
                            <div class="bg-slate-50 dark:bg-[#07172C] rounded-2xl p-4 border border-slate-200 dark:border-[#173863] space-y-3">
                                <div class="flex items-center justify-between">
                                    <span class="text-xs font-bold text-slate-700 dark:text-slate-300">Live Camera Barcode Scanner</span>
                                    <span id="cam-status-pill" class="text-[10px] px-2 py-0.5 rounded-full font-bold bg-slate-200 dark:bg-[#132E52] text-slate-600 dark:text-slate-300">Camera Off</span>
                                </div>

                                <div id="barcode-reader-viewport" class="w-full rounded-xl overflow-hidden bg-black aspect-video max-h-64 flex items-center justify-center text-slate-400 text-xs">
                                    <span>Camera stream will appear here when started</span>
                                </div>

                                <div class="flex flex-wrap gap-2 items-center justify-between pt-1">
                                    <button type="button" id="btn-toggle-cam" onclick="toggleCameraScanner()" class="btn-primary flex-1 !min-h-[40px] h-10 px-4 py-2 rounded-xl text-xs font-bold shadow-sm inline-flex items-center justify-center gap-1.5">
                                        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 10l4.553-2.276A1 1 0 0121 8.618v6.764a1 1 0 01-1.447.894L15 14M5 18h8a2 2 0 002-2V8a2 2 0 00-2-2H5a2 2 0 00-2 2v8a2 2 0 002 2z"/></svg>
                                        <span id="btn-cam-label">Start Camera Scanner</span>
                                    </button>
                                </div>

                                <div id="last-scanned-banner" class="hidden p-2.5 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-xs text-emerald-800 dark:text-emerald-300 font-medium flex items-center justify-between">
                                    <span id="last-scanned-text">Scanned item</span>
                                    <span class="font-bold text-emerald-600 dark:text-emerald-400">✓ Added</span>
                                </div>
                            </div>
                        </div>
                    </div>

                    <!-- Intake Review Form -->
                    <div class="lg:col-span-7">
                        <form method="POST" id="intake-form" class="space-y-4">
                            <input type="hidden" name="csrf_token" value="<?= htmlspecialchars(getCsrfToken()) ?>">
                            <input type="hidden" name="draft_id" id="form-draft-id" value="">
                            <input type="hidden" name="image_path" id="form-image-path" value="">
                            <input type="hidden" name="items_json" id="form-items-json" value="[]">

                            <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
                                <div class="min-w-0 w-full">
                                    <label class="block text-xs font-bold text-slate-600 dark:text-slate-300 mb-1">Supplier</label>
                                    <select name="supplier_id" id="form-supplier" class="w-full">
                                        <option value="">Select or Detect</option>
                                        <?php foreach ($suppliers as $s): ?>
                                            <option value="<?= $s['id'] ?>"><?= htmlspecialchars($s['NAME'] ?? $s['name']) ?></option>
                                        <?php endforeach; ?>
                                    </select>
                                </div>
                                <div class="min-w-0 w-full">
                                    <label class="block text-xs font-bold text-slate-600 dark:text-slate-300 mb-1">Invoice / Ref #</label>
                                    <input type="text" name="invoice_number" id="form-invoice-num" placeholder="e.g. INV-10492" class="w-full">
                                </div>
                                <div class="min-w-0 w-full">
                                    <label class="block text-xs font-bold text-slate-600 dark:text-slate-300 mb-1">Delivery Date</label>
                                    <div class="flex w-full min-w-0">
                                        <input type="date" name="invoice_date" id="form-date" value="<?= date('Y-m-d') ?>"
                                               class="flex-1 min-w-0 w-0">
                                    </div>
                                </div>
                            </div>

                            <!-- Extracted Items Review Table -->
                            <div class="rounded-xl border border-slate-200 dark:border-[#173863] overflow-hidden">
                                <div class="p-3 bg-slate-50 dark:bg-[#07172C] border-b border-slate-200 dark:border-[#173863] flex justify-between items-center gap-2">
                                    <span class="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300">Scanned Delivery Items</span>
                                    <button type="button" onclick="addManualRow()" class="btn-link min-h-[38px] px-3 py-1.5 rounded-lg bg-[#F28C28]/10 text-[#F28C28] hover:bg-[#F28C28]/20 text-xs sm:text-sm font-bold whitespace-nowrap shrink-0">+ Add Row</button>
                                </div>
                                <div class="overflow-x-auto max-h-56">
                                    <table class="w-full text-xs text-left" id="ocr-items-table">
                                        <thead>
                                            <tr>
                                                <th>Detected Description</th>
                                                <th>Mapped Stock Item</th>
                                                <th>Qty</th>
                                                <th></th>
                                            </tr>
                                        </thead>
                                        <tbody id="ocr-table-body">
                                            <tr id="empty-row">
                                                <td colspan="4" class="text-center py-6 text-slate-400">Upload an invoice to auto-extract items, or click "+ Add Row".</td>
                                            </tr>
                                        </tbody>
                                    </table>
                                </div>
                            </div>

                            <div class="flex flex-wrap items-center justify-end gap-3 pt-2">
                                <button type="submit" name="action" value="save_draft" class="btn-secondary min-h-[46px] h-11 px-5 py-2.5 rounded-xl text-sm font-bold shadow-sm whitespace-nowrap shrink-0">
                                    Save as Draft
                                </button>
                                <button type="submit" name="action" value="confirm_delivery" class="btn-primary min-h-[46px] h-11 px-5 py-2.5 rounded-xl text-sm font-bold shadow-md whitespace-nowrap shrink-0">
                                    Confirm Delivery & Update Stock
                                </button>
                            </div>
                        </form>
                    </div>
                </div>
            </div>

        </main>
    </div>

    <!-- OCR Engine, Camera Barcode Scanner, and Client Scripts -->
    <script>
        const catalogItems = <?= json_encode($stockItems) ?>;
        const knownMappings = <?= json_encode($mappings) ?>;
        let html5QrCode = null;
        let isCameraRunning = false;
        let lastScannedCode = '';
        let lastScanTime = 0;

        function scrollToScanner() {
            document.getElementById('scanner-section').scrollIntoView({ behavior: 'smooth' });
        }

        // Intake Mode Switching (OCR vs Camera)
        function switchIntakeMode(mode) {
            const btnOcr = document.getElementById('tab-btn-ocr');
            const btnCam = document.getElementById('tab-btn-cam');
            const boxOcr = document.getElementById('mode-ocr-box');
            const boxCam = document.getElementById('mode-camera-box');

            if (mode === 'ocr') {
                btnOcr.className = 'flex-1 py-2.5 px-3 rounded-lg text-xs font-bold transition-all bg-[#F28C28] text-white shadow-sm inline-flex items-center justify-center gap-1.5';
                btnCam.className = 'flex-1 py-2.5 px-3 rounded-lg text-xs font-bold transition-all text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white inline-flex items-center justify-center gap-1.5';
                boxOcr.classList.remove('hidden');
                boxCam.classList.add('hidden');
                if (isCameraRunning) stopCameraScanner();
            } else {
                btnCam.className = 'flex-1 py-2.5 px-3 rounded-lg text-xs font-bold transition-all bg-[#F28C28] text-white shadow-sm inline-flex items-center justify-center gap-1.5';
                btnOcr.className = 'flex-1 py-2.5 px-3 rounded-lg text-xs font-bold transition-all text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white inline-flex items-center justify-center gap-1.5';
                boxCam.classList.remove('hidden');
                boxOcr.classList.add('hidden');
            }
        }

        // Live Camera Scanner Toggle
        async function toggleCameraScanner() {
            if (isCameraRunning) {
                await stopCameraScanner();
            } else {
                await startCameraScanner();
            }
        }

        async function startCameraScanner() {
            const viewport = document.getElementById('barcode-reader-viewport');
            const btnLabel = document.getElementById('btn-cam-label');
            const pill = document.getElementById('cam-status-pill');

            try {
                if (!html5QrCode) {
                    html5QrCode = new Html5Qrcode("barcode-reader-viewport");
                }

                btnLabel.textContent = 'Starting camera...';
                const config = {
                    fps: 10,
                    qrbox: { width: 250, height: 160 },
                    aspectRatio: 1.777778
                };

                await html5QrCode.start(
                    { facingMode: "environment" },
                    config,
                    (decodedText, decodedResult) => {
                        handleBarcodeScanned(decodedText);
                    },
                    (errorMessage) => {
                        // Frame decode failure (expected per tick)
                    }
                );

                isCameraRunning = true;
                btnLabel.textContent = 'Stop Camera Scanner';
                pill.textContent = 'Live Scanning';
                pill.className = 'text-[10px] px-2 py-0.5 rounded-full font-bold bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300 animate-pulse';
            } catch (err) {
                console.error("Camera startup error:", err);
                alert("Could not access camera. Please check camera permissions or ensure HTTPS/localhost is active.");
                btnLabel.textContent = 'Start Camera Scanner';
                pill.textContent = 'Camera Blocked';
            }
        }

        async function stopCameraScanner() {
            if (html5QrCode && isCameraRunning) {
                try {
                    await html5QrCode.stop();
                } catch (e) {}
                isCameraRunning = false;
                document.getElementById('btn-cam-label').textContent = 'Start Camera Scanner';
                const pill = document.getElementById('cam-status-pill');
                pill.textContent = 'Camera Off';
                pill.className = 'text-[10px] px-2 py-0.5 rounded-full font-bold bg-slate-200 dark:bg-[#132E52] text-slate-600 dark:text-slate-300';
            }
        }

        // Handle Decoded Barcode
        function handleBarcodeScanned(barcode) {
            const now = Date.now();
            // Debounce same barcode within 1.5 seconds
            if (barcode === lastScannedCode && (now - lastScanTime) < 1500) {
                return;
            }
            lastScannedCode = barcode;
            lastScanTime = now;

            // Beep tone via Web Audio API
            playScanBeep();

            // Match barcode against catalog and mappings
            const matchedItemId = findCatalogMatch(barcode);
            const matchedItem = catalogItems.find(c => parseInt(c.id) === parseInt(matchedItemId));
            const itemName = matchedItem ? (matchedItem.NAME || matchedItem.name) : `Barcode: ${barcode}`;

            // Show scan feedback
            const banner = document.getElementById('last-scanned-banner');
            const txt = document.getElementById('last-scanned-text');
            if (banner && txt) {
                txt.textContent = `Scanned: ${itemName} (${barcode})`;
                banner.classList.remove('hidden');
            }

            // Check if already in table
            const tbody = document.getElementById('ocr-table-body');
            const empty = document.getElementById('empty-row');
            if (empty) empty.remove();

            let rowFound = false;
            tbody.querySelectorAll('tr').forEach(tr => {
                const sel = tr.querySelector('.item-select');
                if (sel && parseInt(sel.value) === matchedItemId && matchedItemId > 0) {
                    const qtyInput = tr.querySelector('.item-qty');
                    if (qtyInput) {
                        qtyInput.value = (parseFloat(qtyInput.value) || 0) + 1;
                        rowFound = true;
                    }
                }
            });

            if (!rowFound) {
                const tr = document.createElement('tr');
                tr.innerHTML = `
                    <td><input type="text" class="w-full text-xs p-2 rounded-lg bg-slate-50 dark:bg-[#07172C] item-desc" value="Barcode: ${escapeHtml(barcode)}"></td>
                    <td>
                        <select class="w-full text-xs p-2 rounded-lg bg-slate-50 dark:bg-[#07172C] item-select" onchange="syncJson()">
                            <option value="0">-- Select Catalog Item --</option>
                            ${catalogItems.map(c => `<option value="${c.id}" ${matchedItemId === parseInt(c.id) ? 'selected' : ''}>${escapeHtml(c.NAME || c.name)} (${c.unit})</option>`).join('')}
                        </select>
                    </td>
                    <td><input type="number" step="0.01" class="w-20 text-xs p-2 rounded-lg bg-slate-50 dark:bg-[#07172C] item-qty" value="1" oninput="syncJson()"></td>
                    <td><button type="button" onclick="this.closest('tr').remove(); syncJson();" class="btn-icon w-9 h-9 rounded-lg text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/30 font-bold text-base inline-flex items-center justify-center">&times;</button></td>
                `;
                tbody.appendChild(tr);
            }

            syncJson();
        }

        function playScanBeep() {
            try {
                const audioCtx = new (window.AudioContext || window.webkitAudioContext)();
                const osc = audioCtx.createOscillator();
                const gain = audioCtx.createGain();
                osc.type = 'sine';
                osc.frequency.setValueAtTime(880, audioCtx.currentTime); // 880Hz high note
                gain.gain.setValueAtTime(0.1, audioCtx.currentTime);
                osc.connect(gain);
                gain.connect(audioCtx.destination);
                osc.start();
                osc.stop(audioCtx.currentTime + 0.12);
            } catch (e) {}
        }

        document.getElementById('file-input').addEventListener('change', async function(e) {
            const file = e.target.files[0];
            if (!file) return;

            // Preview image
            const preview = document.getElementById('image-preview');
            preview.src = URL.createObjectURL(file);
            document.getElementById('preview-box').classList.remove('hidden');

            // Upload via AJAX
            const fd = new FormData();
            fd.append('invoice_image', file);
            fd.append('csrf_token', '<?= htmlspecialchars(getCsrfToken()) ?>');

            try {
                const res = await fetch('delivery_intake.php', { method: 'POST', body: fd });
                const data = await res.json();
                if (data.success) {
                    document.getElementById('form-image-path').value = data.image_path;
                }
            } catch (err) {
                console.error('Upload error:', err);
            }

            // Run Tesseract.js in-browser
            runOcr(file);
        });

        // Downsample and apply contrast preprocessing before Tesseract OCR (TC-30)
        async function preprocessImageForOcr(file) {
            return new Promise((resolve) => {
                const img = new Image();
                const objUrl = URL.createObjectURL(file);
                img.onload = () => {
                    URL.revokeObjectURL(objUrl);
                    const maxDim = 1600;
                    let width = img.naturalWidth || img.width;
                    let height = img.naturalHeight || img.height;

                    if (width > maxDim || height > maxDim) {
                        if (width >= height) {
                            height = Math.round((height * maxDim) / width);
                            width = maxDim;
                        } else {
                            width = Math.round((width * maxDim) / height);
                            height = maxDim;
                        }
                    }

                    const canvas = document.createElement('canvas');
                    canvas.width = width;
                    canvas.height = height;
                    const ctx = canvas.getContext('2d');
                    ctx.filter = 'grayscale(100%) contrast(135%)';
                    ctx.drawImage(img, 0, 0, width, height);

                    canvas.toBlob((blob) => {
                        resolve(blob || file);
                    }, 'image/jpeg', 0.85);
                };
                img.onerror = () => {
                    URL.revokeObjectURL(objUrl);
                    resolve(file);
                };
                img.src = objUrl;
            });
        }

        async function runOcr(imageSource) {
            const progressBox = document.getElementById('ocr-progress-box');
            const pText = document.getElementById('ocr-status-text');
            const pBar = document.getElementById('ocr-bar');
            const pPct = document.getElementById('ocr-pct');

            progressBox.classList.remove('hidden');
            pText.textContent = 'Optimizing image resolution...';

            try {
                const optimizedSource = await preprocessImageForOcr(imageSource);
                pText.textContent = 'Initializing OCR engine...';
                const worker = await Tesseract.createWorker('eng');
                pText.textContent = 'Scanning document lines...';

                const ret = await worker.recognize(optimizedSource);
                await worker.terminate();

                progressBox.classList.add('hidden');
                parseOcrResult(ret.data);
            } catch (err) {
                pText.textContent = 'OCR Error: ' + err.message;
            }
        }

        const OCR_NON_ITEM_RE = /\b(sub\s*-?\s*total|grand\s*total|total\s*(due|amount|sales|payable)?|amount\s*due|balance|vatable|vat\s*exempt|vat\s*reg\s*tin|vat|tax|discount|change|cash|card|gcash|maya|paid|payment|tendered|invoice|receipt|delivery\s*slip|order\s*no|ref\s*no|tin\s*(?:no\.?|#|:)|bir|min\s*(?:no\.?|#|:)|serial|permit|date\s*[:\-]|time\s*[:\-]|tel\s*[:\-]|phone|mobile|address|thank\s*you|received\s*by|prepared\s*by|approved\s*by|customer|sold\s*to|item\s*description)\b/i;

        function normalizeOcrUnit(rawUnit) {
            if (!rawUnit) return '';
            const u = rawUnit.toLowerCase().trim();
            if (['kg', 'kgs', 'kilo', 'kilos'].includes(u)) return 'kg';
            if (['g', 'gm', 'gms', 'gram', 'grams'].includes(u)) return 'g';
            if (['l', 'lt', 'ltr', 'liter', 'liters', 'litre', 'litres'].includes(u)) return 'l';
            if (['ml', 'mls', 'milliliter', 'milliliters'].includes(u)) return 'ml';
            if (['pc', 'pcs', 'piece', 'pieces'].includes(u)) return 'pcs';
            return u;
        }

        function convertQtyForCatalogUnit(qty, detectedUnit, catalogUnit) {
            const from = normalizeOcrUnit(detectedUnit);
            const to = normalizeOcrUnit(catalogUnit);
            if (!from || !to || from === to) {
                return { qty, convertedNote: '' };
            }
            if (from === 'g' && to === 'kg') {
                return { qty: parseFloat((qty / 1000).toFixed(4)), convertedNote: `Auto-converted ${qty}g → ${(qty / 1000).toFixed(4)}kg` };
            }
            if (from === 'ml' && to === 'l') {
                return { qty: parseFloat((qty / 1000).toFixed(4)), convertedNote: `Auto-converted ${qty}ml → ${(qty / 1000).toFixed(4)}L` };
            }
            if (from === 'kg' && to === 'g') {
                return { qty: parseFloat((qty * 1000).toFixed(4)), convertedNote: `Auto-converted ${qty}kg → ${(qty * 1000).toFixed(4)}g` };
            }
            if (from === 'l' && to === 'ml') {
                return { qty: parseFloat((qty * 1000).toFixed(4)), convertedNote: `Auto-converted ${qty}L → ${(qty * 1000).toFixed(4)}ml` };
            }
            return { qty, convertedNote: '' };
        }

        function extractLineItemFromText(rawText) {
            let text = rawText.trim();
            if (text.length <= 2) return null;
            if (OCR_NON_ITEM_RE.test(text)) return null;
            // Skip pure date/time or phone lines
            if (/^\s*\d{1,4}[\/\-]\d{1,2}[\/\-]\d{1,4}\s*$/.test(text)) return null;
            if (/^\s*\d{1,2}:\d{2}(\s*[ap]m)?\s*$/i.test(text)) return null;

            // Strip "@ 105.00" unit price expressions, currency-prefixed prices, and trailing money columns
            let working = text
                .replace(/@\s*(?:₱|php|p\.?)?\s*\d[\d,]*(?:\.\d{1,2})?/gi, ' ')
                .replace(/(?:₱|php)\s*\d[\d,]*(?:\.\d{1,2})?/gi, ' ')
                .replace(/\s+\d{1,3}(?:,\d{3})+\.\d{2}\s*$/g, ' ')
                .replace(/\s+\d+\.\d{2}\s*$/g, (m, offset, str) => {
                    // Only strip trailing X.XX money column if another number or unit exists earlier on the line
                    const prefix = str.slice(0, offset);
                    return /\d/.test(prefix) ? ' ' : m;
                })
                .trim();

            let qty = null;
            let unit = '';
            let matchedSlice = '';

            // Priority 1: Explicit multiplier ("3x Fresh Milk" or "Fresh Milk 3x")
            const multLead = working.match(/^\s*(\d+(?:\.\d+)?)\s*[x×]\s+(.+)$/i);
            const multAny = !multLead ? working.match(/(?:^|\s)(\d+(?:\.\d+)?)\s*[x×](?:\s|$)/i) : null;

            // Priority 2: Standalone quantity + unit (space-bounded so SKU codes like OAT-BARISTA-1L are preserved)
            const unitMatch = working.match(/(?:^|\s)(\d+(?:\.\d+)?)\s*(kgs?|grams?|gms?|g|liters?|litres?|ltr|lt|l|ml|pcs?|pieces?|boxes?|packs?|bags?|bottles?|btl|cans?|trays?|units?)(?=\s|$)/i);

            // Priority 3: Standalone quantity token (avoiding hyphenated SKUs and 4-digit years)
            const standaloneMatches = [...working.matchAll(/(?:^|\s)(\d+(?:\.\d+)?)(?=\s|$)/g)]
                .filter(m => {
                    const n = parseFloat(m[1]);
                    return n > 0 && !(Number.isInteger(n) && n >= 1900 && n <= 2099);
                });

            if (multLead) {
                qty = parseFloat(multLead[1]);
                matchedSlice = multLead[0].replace(multLead[2], '');
                working = multLead[2];
            } else if (unitMatch) {
                qty = parseFloat(unitMatch[1]);
                unit = normalizeOcrUnit(unitMatch[2]);
                matchedSlice = unitMatch[0];
                working = working.slice(0, unitMatch.index) + ' ' + working.slice(unitMatch.index + matchedSlice.length);
            } else if (multAny) {
                qty = parseFloat(multAny[1]);
                matchedSlice = multAny[0];
                working = working.slice(0, multAny.index) + ' ' + working.slice(multAny.index + matchedSlice.length);
            } else if (standaloneMatches.length > 0) {
                const pick = standaloneMatches[standaloneMatches.length - 1];
                qty = parseFloat(pick[1]);
                working = working.slice(0, pick.index) + ' ' + working.slice(pick.index + pick[0].length);
            }

            if (qty === null || isNaN(qty) || qty <= 0) return null;

            // Clean description while keeping hyphens inside SKU codes (e.g., OAT-BARISTA-1L)
            const cleanDesc = working
                .replace(/[^\w\s-]/g, ' ')
                .replace(/\s+-\s+/g, ' ')
                .replace(/\s+/g, ' ')
                .trim();

            if (cleanDesc.length < 3 || !/[a-zA-Z]{2,}/.test(cleanDesc)) return null;

            return { desc: cleanDesc, qty, unit };
        }

        function parseOcrResult(ocrData) {
            const rawLines = Array.isArray(ocrData?.lines) && ocrData.lines.length > 0
                ? ocrData.lines.map(l => ({ text: (l.text || '').trim(), confidence: typeof l.confidence === 'number' ? l.confidence : 100 }))
                : String(ocrData?.text || '').split('\n').map(l => ({ text: l.trim(), confidence: 100 }));

            // Auto-fill Invoice / Ref # if empty and detected in header
            const invInput = document.getElementById('form-invoice-num');
            if (invInput && !invInput.value.trim()) {
                for (const line of rawLines) {
                    const invMatch = line.text.match(/(?:invoice|inv|receipt|ref)\s*(?:no\.?|#|:)?\s*([a-z0-9][a-z0-9-]{2,})/i);
                    if (invMatch && /\d/.test(invMatch[1])) {
                        invInput.value = invMatch[1].toUpperCase();
                        break;
                    }
                }
            }

            const detected = [];

            for (let i = 0; i < rawLines.length; i++) {
                const entry = rawLines[i];
                if (!entry.text || entry.text.length <= 2) continue;

                // Two-line thermal receipt pattern: Line 1 = "Oat Milk 1L" or "Fresh Whole Milk", Line 2 = "3 x 105.00"
                const nextEntry = rawLines[i + 1];
                if (
                    nextEntry &&
                    !OCR_NON_ITEM_RE.test(entry.text) &&
                    /[a-zA-Z]{3,}/.test(entry.text)
                ) {
                    const thermalQty = nextEntry.text.match(/^\s*(\d+(?:\.\d+)?)\s*(kgs?|g|l|ml|pcs?)?\s*[x×*]\s*(?:₱|php|p\.?)?\s*\d[\d,]*(?:\.\d{1,2})?/i);
                    if (thermalQty) {
                        const qty = parseFloat(thermalQty[1]);
                        const unit = normalizeOcrUnit(thermalQty[2] || '');
                        const cleanDesc = entry.text.replace(/[^\w\s-]/g, ' ').replace(/\s+/g, ' ').trim();
                        if (cleanDesc.length >= 3 && qty > 0) {
                            detected.push({
                                desc: cleanDesc,
                                qty,
                                unit,
                                confidence: Math.round(Math.min(entry.confidence, nextEntry.confidence))
                            });
                            i++; // consume next line
                            continue;
                        }
                    }
                }

                const parsed = extractLineItemFromText(entry.text);
                if (parsed) {
                    detected.push({
                        desc: parsed.desc,
                        qty: parsed.qty,
                        unit: parsed.unit,
                        confidence: Math.round(entry.confidence)
                    });
                }
            }

            if (detected.length > 0) {
                renderOcrItems(detected);
            } else {
                addManualRow();
            }
        }

        function renderOcrItems(items) {
            const tbody = document.getElementById('ocr-table-body');
            tbody.innerHTML = '';

            items.forEach((it) => {
                const tr = document.createElement('tr');
                const matchedInternal = findCatalogMatch(it.desc);
                const matchedCat = catalogItems.find(c => parseInt(c.id, 10) === parseInt(matchedInternal, 10));
                const conv = matchedCat
                    ? convertQtyForCatalogUnit(it.qty, it.unit || '', matchedCat.unit || '')
                    : { qty: it.qty, convertedNote: '' };

                const conf = typeof it.confidence === 'number' ? it.confidence : 100;
                const isLowConf = conf > 0 && conf < 70; // TC-40 low-confidence warning threshold

                if (isLowConf) {
                    tr.className = 'bg-amber-50/90 dark:bg-amber-950/30 border-l-4 border-amber-500';
                }

                const confBadge = isLowConf
                    ? `<div class="mt-1 inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-amber-100 dark:bg-amber-900/60 text-amber-800 dark:text-amber-200 text-[10px] font-semibold">Low Confidence (${conf}%) - Verify</div>`
                    : '';
                const convBadge = conv.convertedNote
                    ? `<div class="mt-1 inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-emerald-100 dark:bg-emerald-900/50 text-emerald-800 dark:text-emerald-200 text-[10px] font-semibold">${escapeHtml(conv.convertedNote)}</div>`
                    : '';

                tr.innerHTML = `
                    <td>
                        <input type="text" class="w-full text-xs p-2 rounded-lg bg-slate-50 dark:bg-[#07172C] item-desc ${isLowConf ? 'border border-amber-400' : ''}" value="${escapeHtml(it.desc)}" oninput="syncJson()">
                        ${confBadge}${convBadge}
                    </td>
                    <td>
                        <select class="w-full text-xs p-2 rounded-lg bg-slate-50 dark:bg-[#07172C] item-select" onchange="syncJson()">
                            <option value="0">-- Select Catalog Item --</option>
                            ${catalogItems.map(c => `<option value="${c.id}" ${parseInt(matchedInternal, 10) === parseInt(c.id, 10) ? 'selected' : ''}>${escapeHtml(c.NAME || c.name)} (${c.unit})</option>`).join('')}
                        </select>
                    </td>
                    <td><input type="number" step="0.0001" class="w-20 text-xs p-2 rounded-lg bg-slate-50 dark:bg-[#07172C] item-qty ${isLowConf ? 'border border-amber-400' : ''}" value="${conv.qty}" oninput="syncJson()"></td>
                    <td><button type="button" onclick="this.closest('tr').remove(); syncJson();" class="btn-icon w-9 h-9 rounded-lg text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/30 font-bold text-base inline-flex items-center justify-center">&times;</button></td>
                `;
                tbody.appendChild(tr);
            });
            syncJson();
        }

        function findCatalogMatch(desc) {
            const low = desc.toLowerCase().trim();
            if (!low) return 0;

            for (const map of knownMappings) {
                const supId = (map.supplier_item_id || '').toLowerCase();
                if (supId && (low.includes(supId) || supId.includes(low))) {
                    return map.internal_item_id;
                }
            }
            for (const cat of catalogItems) {
                const catName = (cat.NAME || cat.name || '').toLowerCase();
                if (catName && (low.includes(catName) || catName.includes(low))) {
                    return cat.id;
                }
            }

            // Token-overlap fallback for partial receipt names (e.g. "Whole Milk" -> "Fresh Whole Milk")
            const stopWords = new Set(['the', 'and', 'for', 'with', 'pack', 'bag', 'box', 'bottle', 'pcs', 'kg', 'ml']);
            const descTokens = low.split(/[\s-]+/).filter(t => t.length >= 3 && !stopWords.has(t));
            if (descTokens.length === 0) return 0;

            let bestId = 0;
            let bestScore = 0;
            for (const cat of catalogItems) {
                const catTokens = (cat.NAME || cat.name || '').toLowerCase().split(/[\s-]+/).filter(t => t.length >= 3 && !stopWords.has(t));
                const overlap = descTokens.filter(t => catTokens.some(ct => ct === t || ct.includes(t) || t.includes(ct))).length;
                const score = overlap / descTokens.length;
                if (overlap >= 2 || (overlap >= 1 && score >= 0.6)) {
                    if (score > bestScore) {
                        bestScore = score;
                        bestId = cat.id;
                    }
                }
            }
            return bestId;
        }

        function addManualRow() {
            const tbody = document.getElementById('ocr-table-body');
            const empty = document.getElementById('empty-row');
            if (empty) empty.remove();

            const tr = document.createElement('tr');
            tr.innerHTML = `
                <td><input type="text" class="w-full text-xs p-2 rounded-lg bg-slate-50 dark:bg-[#07172C] item-desc" placeholder="Description" oninput="syncJson()"></td>
                <td>
                    <select class="w-full text-xs p-2 rounded-lg bg-slate-50 dark:bg-[#07172C] item-select" onchange="syncJson()">
                        <option value="0">-- Select Catalog Item --</option>
                        ${catalogItems.map(c => `<option value="${c.id}">${escapeHtml(c.NAME || c.name)} (${c.unit})</option>`).join('')}
                    </select>
                </td>
                <td><input type="number" step="0.0001" class="w-20 text-xs p-2 rounded-lg bg-slate-50 dark:bg-[#07172C] item-qty" value="1" oninput="syncJson()"></td>
                <td><button type="button" onclick="this.closest('tr').remove(); syncJson();" class="btn-icon w-9 h-9 rounded-lg text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/30 font-bold text-base inline-flex items-center justify-center">&times;</button></td>
            `;
            tbody.appendChild(tr);
            syncJson();
        }

        function syncJson() {
            const rows = document.querySelectorAll('#ocr-table-body tr');
            const out = [];
            rows.forEach(r => {
                const desc = r.querySelector('.item-desc')?.value.trim();
                const sel = r.querySelector('.item-select')?.value;
                const qty = parseFloat(r.querySelector('.item-qty')?.value);
                if (desc && qty) {
                    out.push({
                        description: desc,
                        internal_item_id: parseInt(sel) || 0,
                        quantity: qty,
                        save_mapping: true
                    });
                }
            });
            document.getElementById('form-items-json').value = JSON.stringify(out);
        }

        document.getElementById('intake-form').addEventListener('submit', function() {
            syncJson();
        });

        function loadDraftForReview(del) {
            document.getElementById('form-draft-id').value = del.id;
            document.getElementById('form-supplier').value = del.supplier_id || '';
            document.getElementById('form-invoice-num').value = del.invoice_number || '';
            document.getElementById('form-date').value = del.invoice_date || '';
            document.getElementById('form-image-path').value = del.image_path || '';

            if (del.image_path) {
                const preview = document.getElementById('image-preview');
                preview.src = '../' + del.image_path;
                document.getElementById('preview-box').classList.remove('hidden');
            }

            try {
                const parsed = JSON.parse(del.extracted_data_json || '[]');
                renderOcrItems(parsed.map(p => ({ desc: p.description, qty: p.quantity })));
            } catch (e) {}

            scrollToScanner();
        }

        function escapeHtml(str) {
            return String(str).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
        }
    </script>
</body>
</html>
