// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa
import org.jetbrains.skia.Surface
import org.jetbrains.skia.Paint
import org.melopresto.shujaa.bindings.songStateTimeline
import org.melopresto.shujaa.bindings.songScene
import java.nio.file.Files
import java.nio.file.Path
import org.json.JSONObject
import javax.imageio.ImageIO
import java.io.ByteArrayInputStream
import kotlin.test.*
class StaffRendererTest {
    @Test fun scaleDotsNameActualNotesAcrossOctaves() {
        val song=checkNotNull(javaClass.getResourceAsStream("/songs/CMajor_Scale_Drill.melosong")).bufferedReader().use{it.readText()}
        val scene=JSONObject(songScene(song,"easy",0u))
        val labels=(0 until scene.getJSONArray("dots").length()).flatMap { i ->
            val members=scene.getJSONArray("dots").getJSONObject(i).getJSONArray("members")
            (0 until members.length()).map { j ->
                val member=members.getJSONObject(j)
                assertTrue(member.has("nPer"))
                member.getString("label")
            }
        }
        assertTrue(labels.contains("Do₀"));assertTrue(labels.contains("Do₁"));assertFalse(labels.contains("Do"))
    }

    @Test fun authoredStateCueArrivesWithTheNewKernelGuide() {
        val song=JSONObject(checkNotNull(javaClass.getResourceAsStream("/songs/CMajor_Scale_Drill.melosong")).bufferedReader().use{it.readText()})
        val next=JSONObject(song.getJSONArray("state_map").getJSONObject(0).toString()).put("revision",2).put("at_us",2_000_000).put("require_gesture",true)
        val at=JSONObject().put("numerator",3).put("denominator",4)
        next.put("source_at",at)
        val configuration=JSONObject(song.getJSONArray("configuration_history").getJSONObject(0).getJSONObject("configuration").toString()).put("generator_cents",720.0)
        song.getJSONArray("configuration_history").put(JSONObject().put("at",at).put("configuration",configuration))
        song.getJSONArray("state_map").put(next)
        val timeline=StateTimeline(songStateTimeline(song.toString()))
        assertEquals(0u,timeline.current(1_999_999).index);assertEquals(1u,timeline.current(2_000_000).index)
        Surface.makeRasterN32Premul(1440,800).use {surface->
            val receipts=(0u..1u).map {index->StaffRenderer(songScene(song.toString(),"easy",index)).use {renderer->
                val receipt=renderer.render(surface.canvas,1440f,800f,if(index==0u)0 else 2_000_000)
                System.getenv("SHUJAA_AUDIO_EVIDENCE")?.let {folder->surface.makeImageSnapshot().use {image->image.encodeToData()!!.use {data->Files.write(Path.of(folder,"desktop-state-$index.png"),data.bytes)}}}
                receipt
            }}
            assertEquals(1,receipts[0].stateMarkers);assertEquals(0,receipts[1].stateMarkers)
            assertTrue(receipts[1].guidePlacements.single{it.id=="0:0"}.y<receipts[0].guidePlacements.single{it.id=="0:0"}.y)
            assertEquals(receipts[0].clefTipX,receipts[1].clefTipX)
            val labels=listOf(2,3).map {index->receipts[1].labelPlacements.single{it.id==song.getJSONArray("notes").getJSONObject(index).getString("id")}}
            assertEquals(labels[0].x,labels[1].x)
            assertTrue(kotlin.math.abs(labels[0].y-labels[1].y)>=15f,"Clipped coincident Mi/Fa bars need separately readable labels at NOW")
        }
    }

    @Test fun sharpAndFlatDurationEdgesStayInsideTheNaturalBarAndKeepTheirTeeth(){
        val shapes=listOf("conventional","triangle-vertex-up","triangle-vertex-down","square-vertex-up","square-edge-up")
        Surface.makeRasterN32Premul(1200,130).use {surface->
            surface.canvas.clear(0xFFFFFFFF.toInt())
            shapes.forEachIndexed {index,shape->
                val left=20f+index*240f
                durationBarPath(shape,left,left+200f,50f,60f).use {path->
                    val bounds=path.computeTightBounds();assertEquals(20f,bounds.top);assertEquals(80f,bounds.bottom)
                    assertTrue(path.isLastContourClosed)
                    Paint().apply {color=0xFF25383D.toInt();isAntiAlias=false}.use{surface.canvas.drawPath(path,it)}
                }
            }
            surface.makeImageSnapshot().use {image->image.encodeToData()!!.use {data->
                val bitmap=ImageIO.read(ByteArrayInputStream(data.bytes))
                fun dark(x:Int,y:Int)=bitmap.getRGB(x,y)!=0xFFFFFFFF.toInt()
                shapes.forEachIndexed {index,shape->val x=40+index*240
                    assertEquals(shape !in listOf("triangle-vertex-up","square-vertex-up"),dark(x,22))
                    assertEquals(shape !in listOf("triangle-vertex-down","square-edge-up"),dark(x,78))
                    assertTrue(dark(x,41));assertTrue(dark(x,59))
                }
                System.getenv("SHUJAA_AUDIO_EVIDENCE")?.let{Files.write(Path.of(it,"desktop-duration-edges.png"),data.bytes)}
            }}
        }
    }
    @Test fun repeatedClefsHaveBothSidesAtInternalAnchorsAndClippedEdgesClose() {
        val song=checkNotNull(javaClass.getResourceAsStream("/songs/CMajor_Scale_Drill.melosong")).bufferedReader().use{it.readText()}
        val scene=JSONObject(songScene(song,"easy",0u))
        // Exercise generic clipping at non-Do boundaries around an internal Do.
        scene.getJSONObject("frame").getJSONArray("segments").getJSONObject(0).put("lower_cents",100.0).put("upper_cents",2300.0)
        StaffRenderer(scene.toString()).use {renderer->Surface.makeRasterN32Premul(1800,800).use {surface->
            val receipt=renderer.render(surface.canvas,1800f,800f,0)
            assertEquals(2,receipt.clefs);assertEquals(1,receipt.topCaps);assertEquals(1,receipt.bottomCaps)
            assertTrue(receipt.closedContours)
            assertEquals(1,receipt.internalAnchors.size)
            surface.makeImageSnapshot().use {image->image.encodeToData()!!.use {data->
                val bitmap=ImageIO.read(ByteArrayInputStream(data.bytes))
                fun dark(x:Int,y:Int):Boolean {val rgb=bitmap.getRGB(x,y);return ((rgb ushr 16) and 255)<100 && ((rgb ushr 8) and 255)<120}
                val tip=receipt.clefTipX.toInt();val anchor=receipt.internalAnchors.single().toInt()
                for(direction in listOf(-1,1)) {
                    val ink=(12..30).sumOf {dy->(tip-130 until tip).count{x->dark(x,anchor+direction*dy)}}
                    assertTrue(ink>20,"Both adjoining crescent outlines must survive at the internal Do")
                }
                for(edge in listOf(30,766)) {
                    val ink=(tip-240 until tip).count{x->(edge-2..edge+2).any{y->dark(x,y)}}
                    assertTrue(ink>12,"Clipped edge must have a closed cap")
                }
                System.getenv("SHUJAA_AUDIO_EVIDENCE")?.let{Files.write(Path.of(it,"desktop-staff-clipped-periods.png"),data.bytes)}
            }}
        }}
    }
    @Test fun nativeStaffUsesKernelSceneAndClosedPartialCrescent() {
        val song=checkNotNull(javaClass.getResourceAsStream("/songs/CMajor_Scale_Drill.melosong")).bufferedReader().use{it.readText()}
        StaffRenderer(songScene(song,"easy",0u)).use {renderer->
            Surface.makeRasterN32Premul(1200,600).use {surface->
                val receipt=renderer.render(surface.canvas,1200f,600f,0)
                assertEquals(1,receipt.clefs);assertEquals(0,receipt.topCaps);assertEquals(0,receipt.bottomCaps)
                assertEquals(566f,receipt.placements.first{it.id=="note-1"}.y,0.01f)
                assertTrue(receipt.placements.map{it.id}.distinct().size==receipt.placements.size)
                surface.makeImageSnapshot().use {image->image.encodeToData()!!.use {data->
                    val bitmap=ImageIO.read(ByteArrayInputStream(data.bytes))
                    for(y in listOf(30,566)){val rgb=bitmap.getRGB(1170,y);assertTrue(((rgb ushr 16) and 255)<110 && ((rgb ushr 8) and 255)<140,"Both canonical Do boundaries need visible staff lines")}
                }}
                val source=JSONObject(song)
                for(note in receipt.placements){val record=source.getJSONArray("notes").let{array->(0 until array.length()).map{array.getJSONObject(it)}.first{it.getString("id")==note.id}};val lattice=record.getJSONObject("note");val guide=receipt.guidePlacements.first{it.id=="${lattice.getInt("n_per")}:${lattice.getInt("n_gen")}"};assertEquals(note.y,guide.y,0.0001f,"Guide center and note lane must align exactly")}
                System.getenv("SHUJAA_AUDIO_EVIDENCE")?.let {folder->surface.makeImageSnapshot().use {image->image.encodeToData()!!.use {Files.write(Path.of(folder,"desktop-staff-scale.png"),it.bytes)}}}
            }
        }
    }
}
