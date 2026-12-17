import bpy
def cuda(S,device='OPTIX'):
 pref=bpy.context.preferences.addons['cycles'].preferences;pref.compute_device_type=device;pref.get_devices()
 for dev in pref.devices:dev.use=dev.type==device
 print('DEVICE',[(dev.name,dev.use)for dev in pref.devices],flush=True)
 S.cycles.device='GPU' if any(dev.use for dev in pref.devices) else 'CPU'
 S.cycles.use_denoising=True
 S.cycles.denoiser='OPENIMAGEDENOISE'
 S.cycles.denoising_use_gpu=True
 S.render.use_persistent_data=True

