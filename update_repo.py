import os, glob, hashlib, gzip, bz2, tarfile, io
import arpy

try:
    import zstandard as zstd
except ImportError:
    zstd = None

REPO_INFO = """Origin: TNG GPS
Label: TNG GPS
Suite: stable
Version: 2.0
Codename: ios
Architectures: iphoneos-arm iphoneos-arm64
Components: main
Description: Repo ca nhan luu tru tweak iOS
"""

def extract_control(deb_path):
    ar = arpy.Archive(deb_path)
    ar.read_all_headers()
    for name, member in ar.archived_files.items():
        fname = name.decode("utf-8", errors="ignore")
        if fname.startswith("control.tar"):
            raw = member.read()
            if fname.endswith(".zst"):
                if not zstd:
                    raise RuntimeError("Can cai thu vien zstandard: pip install zstandard")
                dctx = zstd.ZstdDecompressor()
                tar_bytes = dctx.decompress(raw)
                tf = tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:")
            else:
                tf = tarfile.open(fileobj=io.BytesIO(raw), mode="r:*")
            for m in tf.getmembers():
                if m.name.endswith("control"):
                    return tf.extractfile(m).read().decode("utf-8").strip()
    raise RuntimeError(f"Khong tim thay file control trong {deb_path}")

def get_hashes(data):
    return (
        hashlib.md5(data).hexdigest(),
        hashlib.sha1(data).hexdigest(),
        hashlib.sha256(data).hexdigest(),
        len(data),
    )

def main():
    entries = []
    for deb_path in sorted(glob.glob("debs/*.deb")):
        rel_path = deb_path.replace("\\", "/")
        with open(deb_path, "rb") as f:
            raw = f.read()
        md5, sha1, sha256, size = get_hashes(raw)
        control_text = extract_control(deb_path)
        entry = (
            f"{control_text}\n"
            f"Filename: ./{rel_path}\n"
            f"Size: {size}\n"
            f"MD5sum: {md5}\n"
            f"SHA1: {sha1}\n"
            f"SHA256: {sha256}\n"
        )
        entries.append(entry)

    packages_bytes = ("\n".join(entries) + ("\n" if entries else "")).encode("utf-8")
    gz_bytes = gzip.compress(packages_bytes, compresslevel=9)
    bz2_bytes = bz2.compress(packages_bytes, compresslevel=9)

    with open("Packages", "wb") as f:
        f.write(packages_bytes)
    with open("Packages.gz", "wb") as f:
        f.write(gz_bytes)
    with open("Packages.bz2", "wb") as f:
        f.write(bz2_bytes)

    files = [("Packages", packages_bytes), ("Packages.gz", gz_bytes), ("Packages.bz2", bz2_bytes)]
    md5_lines, sha256_lines = ["MD5Sum:"], ["SHA256:"]
    for name, content in files:
        md5, _, sha256, size = get_hashes(content)
        md5_lines.append(f" {md5} {size} {name}")
        sha256_lines.append(f" {sha256} {size} {name}")

    release_content = REPO_INFO + "\n".join(md5_lines) + "\n" + "\n".join(sha256_lines) + "\n"
    with open("Release", "w", encoding="utf-8", newline="\n") as f:
        f.write(release_content)

    print(f"Da cap nhat thanh cong {len(entries)} goi deb!")

if __name__ == "__main__":
    main()