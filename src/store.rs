use std::fs::{File, TryLockError};
use std::io;
use std::path::{Path, PathBuf};

use crate::error::MemoryError;

pub struct StoreInfo {
    pub name: String,
    pub size_bytes: u64,
}

struct ActiveStore {
    name: String,
    conn: rusqlite::Connection,
    file_identity: FileIdentity,
    // Fields drop in declaration order. Keep the lock until SQLite has closed.
    _store_lock: File,
}

#[derive(Clone, Copy, PartialEq, Eq)]
struct FileIdentity {
    volume: u64,
    id: u128,
}

#[cfg(unix)]
fn file_identity(path: &Path) -> std::io::Result<FileIdentity> {
    use std::os::unix::fs::MetadataExt;

    // Opening and closing another descriptor could release SQLite's POSIX file locks.
    let metadata = std::fs::metadata(path)?;
    Ok(FileIdentity {
        volume: metadata.dev(),
        id: metadata.ino().into(),
    })
}

#[cfg(windows)]
fn file_identity(path: &Path) -> std::io::Result<FileIdentity> {
    use std::mem::{size_of, MaybeUninit};
    use std::os::windows::{fs::OpenOptionsExt, io::AsRawHandle};
    use windows_sys::Win32::Storage::FileSystem::{
        FileIdInfo, GetFileInformationByHandleEx, FILE_ID_INFO, FILE_READ_ATTRIBUTES,
    };

    let file = std::fs::File::options()
        .access_mode(FILE_READ_ATTRIBUTES)
        .open(path)?;
    let mut info = MaybeUninit::<FILE_ID_INFO>::uninit();
    // SAFETY: the handle stays open and the buffer is writable for the full structure.
    let success = unsafe {
        GetFileInformationByHandleEx(
            file.as_raw_handle(),
            FileIdInfo,
            info.as_mut_ptr().cast(),
            size_of::<FILE_ID_INFO>() as u32,
        )
    };
    if success == 0 {
        return Err(std::io::Error::last_os_error());
    }
    // SAFETY: on success the API initialized the structure for FileIdInfo.
    let info = unsafe { info.assume_init() };
    Ok(FileIdentity {
        volume: info.VolumeSerialNumber,
        id: u128::from_le_bytes(info.FileId.Identifier),
    })
}

#[cfg(not(any(unix, windows)))]
fn file_identity(_path: &Path) -> std::io::Result<FileIdentity> {
    Err(io::Error::new(
        io::ErrorKind::Unsupported,
        "store file identity is unavailable on this platform",
    ))
}

fn open_lock_file(path: &Path) -> Result<File, MemoryError> {
    check_not_symlink(path)?;
    let file = File::options()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .open(path)
        .map_err(|error| lock_error(path, error))?;
    if !file
        .metadata()
        .map_err(|error| lock_error(path, error))?
        .is_file()
    {
        return Err(MemoryError::InvalidPath(
            "store lock must be a regular file".into(),
        ));
    }
    Ok(file)
}

fn lock_error(path: &Path, error: io::Error) -> MemoryError {
    tracing::error!(lock = %path.display(), %error, "Store lock operation failed");
    MemoryError::ConnectionFailed("failed to coordinate store access".into())
}

fn lock_store(path: &Path, name: &str) -> Result<File, MemoryError> {
    let file = open_lock_file(path)?;
    match file.try_lock() {
        Ok(()) => Ok(file),
        Err(TryLockError::WouldBlock) => Err(MemoryError::StoreLocked(name.into())),
        Err(TryLockError::Error(error)) => Err(lock_error(path, error)),
    }
}

pub struct StoreManager {
    base_dir: PathBuf,
    active_store: Option<ActiveStore>,
}

fn validate_name(name: &str) -> Result<(), MemoryError> {
    if name.is_empty() || name.len() > 64 {
        return Err(MemoryError::InvalidName(name.into()));
    }
    let mut chars = name.chars();
    if !chars.next().unwrap().is_ascii_alphanumeric() {
        return Err(MemoryError::InvalidName(name.into()));
    }
    if !chars.all(|c| c.is_ascii_alphanumeric() || c == '_' || c == '-') {
        return Err(MemoryError::InvalidName(name.into()));
    }
    let upper = name.to_uppercase();
    let base = upper.split('.').next().unwrap();
    if matches!(
        base,
        "CON"
            | "PRN"
            | "AUX"
            | "NUL"
            | "COM1"
            | "COM2"
            | "COM3"
            | "COM4"
            | "COM5"
            | "COM6"
            | "COM7"
            | "COM8"
            | "COM9"
            | "LPT1"
            | "LPT2"
            | "LPT3"
            | "LPT4"
            | "LPT5"
            | "LPT6"
            | "LPT7"
            | "LPT8"
            | "LPT9"
    ) {
        return Err(MemoryError::InvalidName(name.into()));
    }
    Ok(())
}

fn check_not_symlink(path: &Path) -> Result<(), MemoryError> {
    match std::fs::symlink_metadata(path) {
        Ok(meta) if meta.file_type().is_symlink() => {
            Err(MemoryError::InvalidPath("store path is a symlink".into()))
        }
        Ok(_) => Ok(()),
        Err(error) if error.kind() == io::ErrorKind::NotFound => Ok(()),
        Err(error) => Err(MemoryError::InvalidPath(format!(
            "cannot read metadata for {}: {error}",
            path.display()
        ))),
    }
}

fn resolve_and_verify(base_dir: &Path, name: &str) -> Result<PathBuf, MemoryError> {
    let path = base_dir.join(format!("{name}.db"));
    check_not_symlink(&path)?;
    let canonical_base = std::fs::canonicalize(base_dir).map_err(|e| {
        tracing::error!(
            "Cannot canonicalize base directory {}: {e}",
            base_dir.display()
        );
        MemoryError::InvalidPath("cannot canonicalize base directory".into())
    })?;
    let resolved = canonical_base.join(format!("{name}.db"));
    if !resolved.starts_with(&canonical_base) {
        return Err(MemoryError::InvalidPath(
            "resolved path escapes base directory".into(),
        ));
    }
    Ok(resolved)
}

#[cfg(unix)]
fn has_bad_prefix(p: &Path) -> bool {
    let s = p.to_string_lossy();
    s.starts_with("/dev/") || s.starts_with("/proc/") || s.starts_with("/sys/")
}

#[cfg(windows)]
fn has_bad_prefix(p: &Path) -> bool {
    let s = p.to_string_lossy();
    // Reject UNC network paths (\\server\share) but allow the extended-length
    // path prefix (\\?\) that std::fs::canonicalize() produces on Windows.
    s.starts_with("\\\\") && !s.starts_with("\\\\?\\")
}

#[cfg(not(any(unix, windows)))]
fn has_bad_prefix(_p: &Path) -> bool {
    false
}

impl StoreManager {
    pub fn new() -> Result<Self, MemoryError> {
        let base_dir = match std::env::var("LOCAL_MEMORY_HOME") {
            Ok(val) if !val.is_empty() => {
                let p = PathBuf::from(&val);
                if !p.is_absolute() {
                    return Err(MemoryError::InvalidPath(format!(
                        "LOCAL_MEMORY_HOME must be absolute: {val}"
                    )));
                }
                if p.components()
                    .any(|c| matches!(c, std::path::Component::ParentDir))
                {
                    return Err(MemoryError::InvalidPath(format!(
                        "LOCAL_MEMORY_HOME must not contain '..': {val}"
                    )));
                }
                if has_bad_prefix(&p) {
                    return Err(MemoryError::InvalidPath(format!(
                        "LOCAL_MEMORY_HOME points to a restricted path: {val}"
                    )));
                }
                if p.exists() {
                    let canon = std::fs::canonicalize(&p).map_err(|e| {
                        MemoryError::InvalidPath(format!(
                            "cannot canonicalize LOCAL_MEMORY_HOME: {e}"
                        ))
                    })?;
                    if has_bad_prefix(&canon) {
                        return Err(MemoryError::InvalidPath(format!(
                            "LOCAL_MEMORY_HOME resolves to a restricted path: {}",
                            canon.display()
                        )));
                    }
                    canon
                } else {
                    p
                }
            }
            _ => {
                #[cfg(unix)]
                {
                    dirs::home_dir()
                        .map(|h| h.join(".local-memory-mcp"))
                        .ok_or_else(|| {
                            MemoryError::InvalidPath(
                                "Cannot determine home directory. Set LOCAL_MEMORY_HOME environment variable.".into(),
                            )
                        })?
                }
                #[cfg(windows)]
                {
                    dirs::data_local_dir()
                        .map(|d| d.join("local-memory-mcp"))
                        .ok_or_else(|| {
                            MemoryError::InvalidPath(
                                "Cannot determine home directory. Set LOCAL_MEMORY_HOME environment variable.".into(),
                            )
                        })?
                }
                #[cfg(not(any(unix, windows)))]
                {
                    return Err(MemoryError::InvalidPath(
                        "Cannot determine home directory. Set LOCAL_MEMORY_HOME environment variable.".into(),
                    ));
                }
            }
        };

        std::fs::create_dir_all(&base_dir).map_err(|e| {
            MemoryError::ConnectionFailed(format!(
                "failed to create base directory {}: {e}",
                base_dir.display()
            ))
        })?;

        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            let perms = std::fs::Permissions::from_mode(0o700);
            std::fs::set_permissions(&base_dir, perms).map_err(|e| {
                MemoryError::ConnectionFailed(format!(
                    "failed to set permissions on {}: {e}",
                    base_dir.display()
                ))
            })?;
        }

        Ok(StoreManager {
            base_dir,
            active_store: None,
        })
    }

    pub fn with_base_dir(base_dir: PathBuf) -> Result<Self, MemoryError> {
        std::fs::create_dir_all(&base_dir).map_err(|e| {
            MemoryError::ConnectionFailed(format!(
                "failed to create base directory {}: {e}",
                base_dir.display()
            ))
        })?;
        Ok(StoreManager {
            base_dir,
            active_store: None,
        })
    }

    pub fn open_default(&mut self) -> Result<(), MemoryError> {
        self.switch("default")
    }

    fn lock_directory(&self) -> Result<File, MemoryError> {
        let path = self.base_dir.join(".store-directory.lock");
        let file = open_lock_file(&path)?;
        file.lock().map_err(|error| lock_error(&path, error))?;
        Ok(file)
    }

    fn store_lock_path(&self, identity: FileIdentity) -> PathBuf {
        self.base_dir.join(format!(
            ".store-{:016x}-{:032x}.lock",
            identity.volume, identity.id
        ))
    }

    // A validated destination with the active file identity needs no second open.
    fn prepare_store(&self, name: &str) -> Result<Option<ActiveStore>, MemoryError> {
        let directory_lock = self.lock_directory()?;
        let path = resolve_and_verify(&self.base_dir, name)?;
        let (conn, identity, store_lock) = match file_identity(&path) {
            Ok(identity) => {
                if self
                    .active_store
                    .as_ref()
                    .is_some_and(|active| active.file_identity == identity)
                {
                    return Ok(None);
                }
                let store_lock = lock_store(&self.store_lock_path(identity), name)?;
                drop(directory_lock);
                (crate::db::open(&path)?, identity, store_lock)
            }
            Err(error) if error.kind() == io::ErrorKind::NotFound => {
                // A new database has no identity until SQLite creates it.
                let conn = crate::db::open(&path)?;
                let identity = file_identity(&path).map_err(|error| lock_error(&path, error))?;
                let store_lock = lock_store(&self.store_lock_path(identity), name)?;
                (conn, identity, store_lock)
            }
            Err(error) => return Err(lock_error(&path, error)),
        };
        Ok(Some(ActiveStore {
            name: name.to_string(),
            conn,
            file_identity: identity,
            _store_lock: store_lock,
        }))
    }

    pub fn db(&self) -> Result<&dyn crate::db::Db, MemoryError> {
        match self.active_store {
            Some(ref s) => Ok(&s.conn),
            None => Err(MemoryError::Disconnected),
        }
    }

    pub fn active_name(&self) -> Option<&str> {
        self.active_store.as_ref().map(|s| s.name.as_str())
    }

    pub fn close_active(&mut self) -> Result<(), MemoryError> {
        if let Some(ref store) = self.active_store {
            store
                .conn
                .execute_batch("PRAGMA wal_checkpoint(TRUNCATE)")
                .map_err(|e| {
                    tracing::error!("WAL checkpoint failed: {e}");
                    MemoryError::ConnectionFailed(format!("WAL checkpoint failed: {e}"))
                })?;
            if let Err(e) = store.conn.execute_batch("PRAGMA optimize") {
                tracing::warn!("PRAGMA optimize failed: {e}");
            }
            self.active_store = None;
        }
        Ok(())
    }

    fn close_active_best_effort(&mut self) {
        if let Some(ref store) = self.active_store {
            if let Err(e) = store.conn.execute_batch("PRAGMA wal_checkpoint(TRUNCATE)") {
                tracing::warn!("WAL checkpoint failed during drop: {e}");
            }
            if let Err(e) = store.conn.execute_batch("PRAGMA optimize") {
                tracing::warn!("PRAGMA optimize failed during drop: {e}");
            }
        }
        self.active_store = None;
    }

    /// Opens the destination before closing the current store.
    /// A failed switch or an alias of the active file leaves the current store active.
    pub fn switch(&mut self, name: &str) -> Result<(), MemoryError> {
        validate_name(name)?;
        if self.active_name() == Some(name) {
            return Ok(());
        }
        if let Some(destination) = self.prepare_store(name)? {
            self.close_active()?;
            self.active_store = Some(destination);
        }
        Ok(())
    }

    pub fn list(&self) -> Result<Vec<StoreInfo>, MemoryError> {
        let mut stores = Vec::new();
        let entries = std::fs::read_dir(&self.base_dir).map_err(|e| {
            tracing::error!("read_dir failed: {e}");
            MemoryError::QueryFailed("failed to list stores".into())
        })?;
        for entry in entries.flatten() {
            let path = entry.path();
            let Ok(meta) = std::fs::symlink_metadata(&path) else {
                continue;
            };
            if meta.file_type().is_symlink() {
                continue;
            }
            if !meta.is_file() {
                continue;
            }
            let Some(ext) = path.extension() else {
                continue;
            };
            if ext != "db" {
                continue;
            };
            let Some(stem) = path.file_stem().and_then(|s| s.to_str()) else {
                continue;
            };
            let name = stem.to_string();
            let mut size = meta.len();
            for suffix in &["-wal", "-shm"] {
                let aux = self.base_dir.join(format!("{name}.db{suffix}"));
                if let Ok(m) = std::fs::metadata(&aux) {
                    size += m.len();
                }
            }
            stores.push(StoreInfo {
                name,
                size_bytes: size,
            });
        }
        stores.sort_by(|a, b| a.name.cmp(&b.name));
        Ok(stores)
    }

    pub fn delete(&self, name: &str) -> Result<(), MemoryError> {
        validate_name(name)?;
        if self.active_name() == Some(name) {
            return Err(MemoryError::ActiveStoreDeletion(name.into()));
        }
        let _directory_lock = self.lock_directory()?;
        let db_path = resolve_and_verify(&self.base_dir, name)?;
        let target_identity = match file_identity(&db_path) {
            Ok(identity) => identity,
            Err(error) if error.kind() == io::ErrorKind::NotFound => {
                return Err(MemoryError::NotFound(name.into()));
            }
            Err(error) => {
                tracing::error!(store = name, %error, "Failed to verify store file identity");
                return Err(MemoryError::DeleteFailed(
                    "could not verify store file identity".into(),
                ));
            }
        };
        if self
            .active_store
            .as_ref()
            .is_some_and(|active| active.file_identity == target_identity)
        {
            return Err(MemoryError::ActiveStoreDeletion(name.into()));
        }
        let lock_path = self.store_lock_path(target_identity);
        let store_lock = lock_store(&lock_path, name)?;
        for suffix in &[".db-shm", ".db-wal"] {
            let aux = self.base_dir.join(format!("{name}{suffix}"));
            if aux.exists() {
                let _ = std::fs::remove_file(&aux);
            }
        }
        remove_with_retry(&db_path).map_err(|e| {
            tracing::error!("Failed to delete store {name}: {e}");
            MemoryError::DeleteFailed(format!("failed to delete store '{name}'"))
        })?;
        // Keep the directory lock while removing the unlocked identity lockfile.
        drop(store_lock);
        if let Err(error) = std::fs::remove_file(&lock_path) {
            tracing::warn!(lock = %lock_path.display(), %error, "Could not clean up store lockfile");
        }
        Ok(())
    }
}

fn remove_with_retry(path: &std::path::Path) -> std::io::Result<()> {
    let mut last_err = None;
    for _ in 0..3 {
        match std::fs::remove_file(path) {
            Ok(()) => return Ok(()),
            Err(e) => {
                let retry = e.kind() == std::io::ErrorKind::PermissionDenied
                    || e.raw_os_error() == Some(32);
                if retry {
                    last_err = Some(e);
                    std::thread::sleep(std::time::Duration::from_millis(100));
                } else {
                    return Err(e);
                }
            }
        }
    }
    Err(last_err.unwrap())
}

impl Drop for StoreManager {
    fn drop(&mut self) {
        self.close_active_best_effort();
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::memories::InsertMemoryParams;
    use tempfile::TempDir;

    fn remember(mgr: &StoreManager, content: &str) -> String {
        mgr.db()
            .unwrap()
            .insert_memory(&InsertMemoryParams {
                actor_id: "test",
                namespace: None,
                strategy: "semantic",
                content,
                metadata: None,
                source_session_id: None,
                embedding: None,
            })
            .unwrap()
            .id
    }

    fn recall(mgr: &StoreManager, id: &str) -> String {
        mgr.db().unwrap().get_memory("test", id).unwrap().content
    }

    #[test]
    fn test_open_default() {
        let dir = TempDir::new().unwrap();
        let mut mgr = StoreManager::with_base_dir(dir.path().to_path_buf()).unwrap();
        mgr.open_default().unwrap();
        assert_eq!(mgr.active_name(), Some("default"));
    }

    #[test]
    fn test_db_before_open() {
        let dir = TempDir::new().unwrap();
        let mgr = StoreManager::with_base_dir(dir.path().to_path_buf()).unwrap();
        assert!(matches!(mgr.db(), Err(MemoryError::Disconnected)));
    }

    #[test]
    fn test_env_var_relative_rejected() {
        std::env::set_var("LOCAL_MEMORY_HOME", "relative/path");
        let result = StoreManager::new();
        std::env::remove_var("LOCAL_MEMORY_HOME");
        assert!(matches!(result, Err(MemoryError::InvalidPath(_))));
    }

    #[test]
    fn test_validate_name_invalid() {
        assert!(validate_name("").is_err());
        assert!(validate_name("-bad").is_err());
        assert!(validate_name("_bad").is_err());
        assert!(validate_name(&"a".repeat(65)).is_err());
        assert!(validate_name("CON").is_err());
        assert!(validate_name("nul").is_err());
        assert!(validate_name("com1").is_err());
    }

    #[test]
    fn test_switch_creates_new_store() {
        let dir = TempDir::new().unwrap();
        let mut mgr = StoreManager::with_base_dir(dir.path().to_path_buf()).unwrap();
        mgr.open_default().unwrap();
        mgr.switch("work").unwrap();
        assert_eq!(mgr.active_name(), Some("work"));
        assert!(dir.path().join("work.db").exists());
    }

    #[test]
    fn test_switch_to_corrupt_store_preserves_original_reads_and_writes() {
        let dir = TempDir::new().unwrap();
        let mut mgr = StoreManager::with_base_dir(dir.path().to_path_buf()).unwrap();
        mgr.open_default().unwrap();
        let original = remember(&mgr, "before corrupt switch");
        std::fs::write(dir.path().join("corrupt.db"), b"not a SQLite database").unwrap();

        assert!(matches!(
            mgr.switch("corrupt"),
            Err(MemoryError::ConnectionFailed(message)) if message == "failed to configure database"
        ));
        assert_eq!(mgr.active_name(), Some("default"));
        assert_eq!(recall(&mgr, &original), "before corrupt switch");
        let subsequent = remember(&mgr, "after corrupt switch");
        assert_eq!(recall(&mgr, &subsequent), "after corrupt switch");
    }

    #[test]
    fn test_switch_to_locked_store_preserves_original_reads_and_writes() {
        let dir = TempDir::new().unwrap();
        let mut mgr = StoreManager::with_base_dir(dir.path().to_path_buf()).unwrap();
        mgr.open_default().unwrap();
        let original = remember(&mgr, "before locked switch");
        let mut other = StoreManager::with_base_dir(dir.path().to_path_buf()).unwrap();
        other.switch("busy").unwrap();

        assert!(matches!(
            mgr.switch("busy"),
            Err(MemoryError::StoreLocked(name)) if name == "busy"
        ));
        assert_eq!(mgr.active_name(), Some("default"));
        assert_eq!(recall(&mgr, &original), "before locked switch");
        let subsequent = remember(&mgr, "after locked switch");
        assert_eq!(recall(&mgr, &subsequent), "after locked switch");
    }

    #[test]
    fn test_switch_to_existing_store_checkpoints_and_releases_original() {
        let dir = TempDir::new().unwrap();
        let mut mgr = StoreManager::with_base_dir(dir.path().to_path_buf()).unwrap();
        mgr.open_default().unwrap();
        let original = remember(&mgr, "persisted from the original WAL");

        let mut other = StoreManager::with_base_dir(dir.path().to_path_buf()).unwrap();
        other.switch("work").unwrap();
        let destination = remember(&other, "already in the destination");
        other.close_active().unwrap();

        let wal = dir.path().join("default.db-wal");
        assert!(std::fs::metadata(&wal).unwrap().len() > 32);
        mgr.switch("work").unwrap();
        assert_eq!(mgr.active_name(), Some("work"));
        match std::fs::metadata(&wal) {
            Ok(metadata) => assert_eq!(metadata.len(), 0, "old WAL was not truncated"),
            Err(error) => assert_eq!(error.kind(), io::ErrorKind::NotFound),
        }
        assert_eq!(recall(&mgr, &destination), "already in the destination");

        other.open_default().unwrap();
        assert_eq!(recall(&other, &original), "persisted from the original WAL");
    }

    #[test]
    fn test_switch_releases_prepared_destination_when_checkpoint_fails() {
        let dir = TempDir::new().unwrap();
        let mut mgr = StoreManager::with_base_dir(dir.path().to_path_buf()).unwrap();
        mgr.open_default().unwrap();
        let original = remember(&mgr, "persisted before checkpoint failure");
        // A write transaction on the same connection prevents a WAL checkpoint.
        mgr.active_store
            .as_ref()
            .unwrap()
            .conn
            .execute_batch("BEGIN IMMEDIATE")
            .unwrap();

        assert!(matches!(
            mgr.switch("work"),
            Err(MemoryError::ConnectionFailed(message)) if message.starts_with("WAL checkpoint failed:")
        ));
        assert_eq!(mgr.active_name(), Some("default"));
        assert_eq!(
            recall(&mgr, &original),
            "persisted before checkpoint failure"
        );
        assert!(
            dir.path().join("work.db").is_file(),
            "destination was not prepared"
        );

        let mut other = StoreManager::with_base_dir(dir.path().to_path_buf()).unwrap();
        other.switch("work").unwrap();
        assert_eq!(other.active_name(), Some("work"));
        mgr.active_store
            .as_ref()
            .unwrap()
            .conn
            .execute_batch("ROLLBACK")
            .unwrap();
        let subsequent = remember(&mgr, "after checkpoint failure");
        assert_eq!(recall(&mgr, &subsequent), "after checkpoint failure");
    }

    #[test]
    fn test_switch_invalid_name() {
        let dir = TempDir::new().unwrap();
        let mut mgr = StoreManager::with_base_dir(dir.path().to_path_buf()).unwrap();
        mgr.open_default().unwrap();
        assert!(matches!(
            mgr.switch("../evil"),
            Err(MemoryError::InvalidName(_))
        ));
        assert_eq!(mgr.active_name(), Some("default"));
        assert!(matches!(mgr.switch(""), Err(MemoryError::InvalidName(_))));
        assert_eq!(mgr.active_name(), Some("default"));
        assert!(matches!(
            mgr.switch(&"a".repeat(65)),
            Err(MemoryError::InvalidName(_))
        ));
        assert_eq!(mgr.active_name(), Some("default"));
    }

    #[test]
    fn test_delete_store() {
        let dir = TempDir::new().unwrap();
        let mut mgr = StoreManager::with_base_dir(dir.path().to_path_buf()).unwrap();
        mgr.open_default().unwrap();
        mgr.switch("temp").unwrap();
        mgr.switch("default").unwrap();
        mgr.delete("temp").unwrap();
        assert!(!dir.path().join("temp.db").exists());
    }

    #[test]
    fn test_delete_active_store() {
        let dir = TempDir::new().unwrap();
        let mut mgr = StoreManager::with_base_dir(dir.path().to_path_buf()).unwrap();
        mgr.open_default().unwrap();
        assert!(matches!(
            mgr.delete("default"),
            Err(MemoryError::ActiveStoreDeletion(_))
        ));
    }

    #[test]
    fn test_delete_case_variant_preserves_active_store() {
        let dir = TempDir::new().unwrap();
        let mut mgr = StoreManager::with_base_dir(dir.path().to_path_buf()).unwrap();
        mgr.open_default().unwrap();
        let memory = mgr
            .db()
            .unwrap()
            .insert_memory(&crate::memories::InsertMemoryParams {
                actor_id: "test",
                namespace: None,
                strategy: "semantic",
                content: "keep this record",
                metadata: None,
                source_session_id: None,
                embedding: None,
            })
            .unwrap();

        let uppercase = dir.path().join("DEFAULT.db");
        if uppercase.exists() {
            assert!(matches!(
                mgr.delete("DEFAULT"),
                Err(MemoryError::ActiveStoreDeletion(_))
            ));
        } else {
            // On a case-sensitive volume, the differently named store is deletable.
            drop(crate::db::open(&uppercase).unwrap());
            mgr.delete("DEFAULT").unwrap();
            assert!(!uppercase.exists());
        }

        mgr.close_active().unwrap();
        mgr.open_default().unwrap();
        let persisted = mgr.db().unwrap().get_memory("test", &memory.id).unwrap();
        assert_eq!(persisted.content, "keep this record");
    }

    #[test]
    fn test_delete_hard_link_to_active_store() {
        let dir = TempDir::new().unwrap();
        let mut mgr = StoreManager::with_base_dir(dir.path().to_path_buf()).unwrap();
        mgr.open_default().unwrap();
        let alias = dir.path().join("alias.db");
        std::fs::hard_link(dir.path().join("default.db"), &alias).unwrap();

        assert!(matches!(
            mgr.delete("alias"),
            Err(MemoryError::ActiveStoreDeletion(_))
        ));
        assert!(alias.exists());
    }

    #[test]
    fn test_delete_nonexistent() {
        let dir = TempDir::new().unwrap();
        let mgr = StoreManager::with_base_dir(dir.path().to_path_buf()).unwrap();
        assert!(matches!(mgr.delete("nope"), Err(MemoryError::NotFound(_))));
    }

    #[test]
    fn test_symlink_rejected() {
        let dir = TempDir::new().unwrap();
        let mut mgr = StoreManager::with_base_dir(dir.path().to_path_buf()).unwrap();
        mgr.open_default().unwrap();
        // Create a symlink posing as a store
        let target = dir.path().join("default.db");
        let link = dir.path().join("evil.db");
        #[cfg(unix)]
        std::os::unix::fs::symlink(&target, &link).unwrap();
        #[cfg(windows)]
        std::os::windows::fs::symlink_file(&target, &link).unwrap();
        let result = mgr.switch("evil");
        assert!(matches!(result, Err(MemoryError::InvalidPath(_))));
        assert_eq!(mgr.active_name(), Some("default"));
    }

    #[test]
    fn test_resolve_and_verify_rejects_missing_base() {
        // If base_dir doesn't exist, canonicalize fails and returns error (not silent fallback)
        let nonexistent = std::path::PathBuf::from("/tmp/nonexistent_test_dir_12345");
        assert!(!nonexistent.exists());
        let result = resolve_and_verify(&nonexistent, "test");
        assert!(matches!(result, Err(MemoryError::InvalidPath(_))));
    }
}
