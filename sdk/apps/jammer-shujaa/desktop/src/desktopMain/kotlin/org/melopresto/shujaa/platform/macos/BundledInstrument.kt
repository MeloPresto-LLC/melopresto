// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa.platform.macos

import java.nio.file.Files
import java.nio.file.Path
import java.nio.file.StandardCopyOption
import java.security.MessageDigest

/** Keep saved VST3 states usable after moving/updating the app. Never replace an older version. */
internal object BundledInstrument {
    private fun contents(root:Path):List<Path> = Files.walk(root).use{paths->paths.sorted().toList().onEach {
        check(!Files.isSymbolicLink(it)){"Bundled instrument contains an unsupported symbolic link"}
    }}
    private fun digest(root:Path):String {
        val hash=MessageDigest.getInstance("SHA-256")
        contents(root).forEach {path->
            hash.update(root.relativize(path).toString().toByteArray());hash.update(0.toByte())
            hash.update(if(Files.isDirectory(path)) 1.toByte() else 2.toByte())
            if(Files.isRegularFile(path)) {
                hash.update(java.nio.ByteBuffer.allocate(8).putLong(Files.size(path)).array())
                Files.newInputStream(path).use{input->val bytes=ByteArray(65536);while(true){val count=input.read(bytes);if(count<0)break;hash.update(bytes,0,count)}}
            }
        }
        return hash.digest().joinToString(""){"%02x".format(it)}
    }
    @Synchronized fun install(resources:Path,data:Path):Path {
        val source=resources.resolve("instruments/MeloPresto Synth.vst3")
        check(Files.isDirectory(source)){"The bundled instrument is missing. Reinstall Jammer Shujaa."}
        val identity=digest(source)
        val cache=data.resolve("instruments");Files.createDirectories(cache)
        val version=cache.resolve(identity)
        val destination=version.resolve("MeloPresto Synth.vst3")
        if(!Files.exists(version)) {
            val staging=Files.createTempDirectory(cache,".installing-")
            try {
                contents(source).forEach {path->
                    val target=staging.resolve("MeloPresto Synth.vst3").resolve(source.relativize(path))
                    if(Files.isDirectory(path))Files.createDirectories(target)
                    else Files.copy(path,target,StandardCopyOption.COPY_ATTRIBUTES)
                }
                check(digest(staging.resolve("MeloPresto Synth.vst3"))==identity){"Bundled instrument changed during installation"}
                try{Files.move(staging,version,StandardCopyOption.ATOMIC_MOVE)}
                catch(error:java.nio.file.FileSystemException){if(!Files.isDirectory(version))throw error}
            }finally {
                if(Files.exists(staging))Files.walk(staging).use{it.sorted(Comparator.reverseOrder()).forEach(Files::delete)}
            }
        }
        check(digest(destination)==identity){"The cached instrument is damaged: $destination"}
        return version
    }
}
