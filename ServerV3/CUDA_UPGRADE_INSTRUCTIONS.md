# 🚀 CUDA GPU Acceleration Setup Guide

## الملخص (Summary)
This guide walks you through enabling CUDA GPU acceleration for YOLOv8 inference on the Smart Cart AI Server to achieve ~2-3x faster `/scan` response times.

---

## ✅ المتطلبات (Prerequisites)

### الأجهزة (Hardware)
- ✅ **NVIDIA GPU detected:** RTX 3050 Laptop (4GB VRAM)
- ✅ **CUDA Driver installed:** 13.2 (detected via `nvidia-smi`)
- ✅ **VRAM Available:** ~3GB free (sufficient for YOLOv8)

### البرمجيات (Software)
- ✅ **Python:** 3.12 (or compatible version)
- ✅ **pip:** Latest version recommended
- ✅ **Code Changes:** Already applied to `requirements.txt` and `model.py`

---

## 📦 خطوات التثبيت (Installation Steps)

### **Option A: Fresh Install (Recommended)**

```powershell
# 1. Navigate to ServerV3 directory
cd ServerV3

# 2. Backup current environment (optional)
pip freeze > backup_requirements_cpu.txt

# 3. Uninstall CPU-only PyTorch
pip uninstall torch torchvision -y

# 4. Install CUDA-enabled PyTorch from updated requirements
pip install -r requirements.txt --force-reinstall

# 5. Verify CUDA is detected
python -c "import torch; print('✅ CUDA Available:', torch.cuda.is_available()); print('GPU:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CPU-only')"
```

**Expected Output:**
```
✅ CUDA Available: True
GPU: NVIDIA GeForce RTX 3050 Laptop GPU
```

---

### **Option B: Virtual Environment Install (Cleanest)**

```powershell
# 1. Create new virtual environment
python -m venv venv_cuda

# 2. Activate it
.\venv_cuda\Scripts\Activate.ps1

# 3. Install all dependencies with CUDA support
pip install -r requirements.txt

# 4. Verify CUDA
python -c "import torch; print('CUDA:', torch.cuda.is_available())"
```

---

## 🧪 اختبار التثبيت (Verification Tests)

### **Test 1: CUDA Detection**
```powershell
python -c "import torch; print('CUDA Available:', torch.cuda.is_available()); print('Device Count:', torch.cuda.device_count()); print('Device Name:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'N/A'); print('CUDA Version:', torch.version.cuda if torch.cuda.is_available() else 'N/A')"
```

**Expected:**
```
CUDA Available: True
Device Count: 1
Device Name: NVIDIA GeForce RTX 3050 Laptop GPU
CUDA Version: 12.1
```

---

### **Test 2: Server Startup Logs**
```powershell
# Start server in production mode
.\manage.ps1 run-prod
```

**Look for these log lines:**
```
[MODEL] CUDA detected: NVIDIA GeForce RTX 3050 Laptop GPU (4.0 GB) | CUDA Version: 12.1
[MODEL] Loading model 'best.pt' on CUDA...
[MODEL] Model 'best.pt' ready on CUDA | Warm-up: 125.3ms | Classes: {0: 'can', 1: 'glass', 2: 'bottle'}
```

If you see `Running on CPU` warning instead, the installation failed.

---

### **Test 3: Inference Benchmark**

```powershell
# Method 1: Using test endpoint (if available)
Invoke-RestMethod -Uri "http://localhost:8000/api/test/benchmark" -Method GET

# Method 2: Manual timing with real image
Measure-Command {
    $image = [System.IO.File]::ReadAllBytes("path\to\test_image.jpg")
    Invoke-RestMethod -Uri "http://localhost:8000/scan" -Method POST -ContentType "image/jpeg" -Body $image
}
```

**Expected Results:**
| Metric | CPU (Before) | GPU (After) |
|--------|-------------|-------------|
| Inference Time | 200-400ms | 50-150ms |
| `/scan` Response | 300-500ms | 100-250ms |

---

## 🔧 استكشاف الأخطاء (Troubleshooting)

### **Problem 1: `torch.cuda.is_available()` returns `False`**

**Possible Causes:**
1. **Wrong PyTorch version installed** (CPU-only variant)
   ```powershell
   # Check installed version
   python -c "import torch; print(torch.__version__)"
   # Should be: 2.4.x+cu121 (NOT 2.4.x+cpu)
   ```

2. **Index URL not respected during install**
   ```powershell
   # Force reinstall with explicit index
   pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121 --force-reinstall
   ```

3. **CUDA driver incompatibility** (unlikely with 13.2 driver)
   ```powershell
   # Verify driver
   nvidia-smi
   # Should show CUDA Version: 13.2 or higher
   ```

---

### **Problem 2: `ModuleNotFoundError: No module named 'torch'`**

**Solution:**
```powershell
# Reinstall all dependencies
pip install -r requirements.txt
```

---

### **Problem 3: Server starts but still uses CPU**

**Check logs carefully:**
```
[MODEL] CUDA not available. Running on CPU. For GPU acceleration, install PyTorch with CUDA support.
```

This means PyTorch CUDA installation failed. Repeat Option A above.

---

### **Problem 4: Out of VRAM errors**

**Symptoms:**
```
RuntimeError: CUDA out of memory. Tried to allocate X.XX GiB
```

**Solutions:**
1. Close other GPU-intensive applications (browsers, games, etc.)
2. Check VRAM usage: `nvidia-smi`
3. Reduce batch size (if using batch inference - not applicable to current `/scan` endpoint)

---

## 📊 الأداء المتوقع (Expected Performance)

### **Baseline (CPU-only):**
- **Hardware:** Intel/AMD CPU
- **Inference Time:** 200-400ms per frame
- **Model Load Time:** 2-5 seconds
- **RAM Usage:** ~1-2 GB

### **After CUDA (GPU):**
- **Hardware:** RTX 3050 Laptop (4GB VRAM)
- **Inference Time:** 50-150ms per frame (**~3x faster**)
- **Model Load Time:** 3-6 seconds (slight overhead for CUDA initialization)
- **VRAM Usage:** ~1 GB
- **RAM Usage:** Similar

### **Real-World Impact:**
- `/scan` endpoint latency: **~250ms reduction**
- Throughput: Can handle more simultaneous scans
- User experience: Near-instant waste classification

---

## ⚠️ ملاحظات مهمة (Important Notes)

1. **VRAM Sharing:** Windows WDDM mode shares VRAM with display driver (~1GB reserved). Remaining 3GB is sufficient for YOLOv8.

2. **Power Management:** Laptop GPUs may throttle under battery power. For best performance, keep laptop plugged in during heavy usage.

3. **CUDA Version:** PyTorch CUDA 12.1 is forward-compatible with CUDA 13.2 driver. No driver downgrade needed.

4. **Automatic Fallback:** If CUDA initialization fails at runtime, the server automatically falls back to CPU inference with a warning log.

5. **Multiple Models:** Loading multiple large models simultaneously may exceed 4GB VRAM. The current system loads one model at a time by default.

---

## 🔄 العودة للـ CPU (Rollback to CPU)

If you need to revert to CPU-only mode:

```powershell
# 1. Restore backup (if created)
pip install -r backup_requirements_cpu.txt --force-reinstall

# OR reinstall CPU-only PyTorch manually:
pip uninstall torch torchvision -y
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu

# 2. Verify CPU mode
python -c "import torch; print('CUDA:', torch.cuda.is_available())"
# Should output: CUDA: False
```

---

## 📚 مراجع إضافية (Additional References)

- **PyTorch Installation Guide:** https://pytorch.org/get-started/locally/
- **CUDA Compatibility:** https://docs.nvidia.com/deploy/cuda-compatibility/
- **YOLOv8 GPU Support:** https://docs.ultralytics.com/guides/nvidia-jetson/

---

## ✅ الخلاصة (Summary Checklist)

- [ ] NVIDIA GPU detected via `nvidia-smi`
- [ ] CPU-only PyTorch uninstalled
- [ ] CUDA-enabled PyTorch installed from `requirements.txt`
- [ ] `torch.cuda.is_available()` returns `True`
- [ ] Server logs show `CUDA detected` during startup
- [ ] `/scan` response time improved significantly
- [ ] Changelog entry created in `DOC/changelog/2026-12.md`

---

**🎯 للمساعدة الإضافية، راجع:**
- `DOC/systems/SERVERV3_FASTAPI_AI.md`
- `DOC/changelog/2026-12.md`
- Server logs: Check for `[MODEL]` prefix during startup
