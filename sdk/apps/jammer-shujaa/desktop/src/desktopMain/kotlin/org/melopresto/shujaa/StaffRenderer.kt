// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
package org.melopresto.shujaa

import org.jetbrains.skia.*
import org.json.JSONArray
import org.json.JSONObject
import kotlin.math.ceil
import kotlin.math.floor

private fun JSONArray.objects()=(0 until length()).map(::getJSONObject)

/** Presentation transforms only. Musical positions, glyphs, labels, and staff
 * metrics arrive together from the Kernel-generated scene. The same renderer
 * runs in the live Compose canvas and offscreen visual acceptance tests. */
class StaffRenderer(sceneJson:String):AutoCloseable {
    private val scene=JSONObject(sceneJson)
    private val notes=scene.getJSONArray("notes").objects()
    private val noteIntervals=TimeIntervals(notes,{it.getLong("onset_us")},{it.getLong("onset_us")+it.getLong("duration_us")})
    private val cueIntervals=TimeIntervals(notes.filter{it.getBoolean("target")},{it.getLong("cue_at_us")},{it.getLong("onset_us")+it.getLong("duration_us")})
    private val beats=TimeIntervals(scene.getJSONArray("beats").objects(),{it.getLong("at_us")},{it.getLong("at_us")})
    private val stateCues=TimeIntervals(scene.optJSONArray("state_cues")?.objects().orEmpty(),{it.getLong("at_us")},{it.getLong("at_us")})
    private val allGuide=scene.getJSONObject("guide").getJSONArray("cells").objects()
    // Viewport includes every authored class plus neighboring spellings. This
    // crops the guide, never the song, instrument range, or note identities.
    private val guide=allGuide.filter{it.getInt("n_gen") in (notes.minOf{n->n.getInt("n_gen")}-1)..(notes.maxOf{n->n.getInt("n_gen")}+1)}
    private val model=scene.getJSONObject("model")
    private val metrics=scene.getJSONObject("glyph_rendering")
    private val segments=scene.getJSONObject("frame").getJSONArray("segments").objects()
    private val lower=segments.minOf {it.getDouble("lower_cents")}
    private val upper=segments.maxOf {it.getDouble("upper_cents")}
    private val period=model.getDouble("period_cents")
    private val origin=scene.getJSONObject("origins").getDouble("do_cents_above_extent_lower")
    private val typeface=Data.makeFromBytes(checkNotNull(javaClass.getResourceAsStream("/fonts/NotoSans.ttf")).use{it.readBytes()}).use {checkNotNull(FontMgr.default.makeFromData(it))}
    private val font=Font(typeface,13f)
    private data class Glyph(val path:Path,val x:Float,val y:Float,val units:Float,val cents:Float,val stroke:Float,val fill:String)
    private val glyphs=metrics.getJSONArray("glyphs").objects().associate {value->
        val markup=value.getString("markup")
        fun attribute(name:String)=Regex("(?:^|\\s)$name=\"([^\"]*)\"").find(markup)?.groupValues?.get(1)
        value.getString("slug") to Glyph(checkNotNull(Path.makeFromSVGString(checkNotNull(attribute("d")))),value.getDouble("anchor_x").toFloat(),value.getDouble("anchor_y").toFloat(),value.getDouble("design_height").toFloat(),value.getDouble("staff_height_cents").toFloat(),attribute("stroke-width")?.toFloat() ?: 0f,attribute("fill") ?: "black")
    }
    data class Placement(val id:String,val x:Float,val y:Float)
    data class Receipt(val clefs:Int,val topCaps:Int,val bottomCaps:Int,val placements:List<Placement>,val clefTipX:Float,val internalAnchors:List<Float>,val closedContours:Boolean,val guidePlacements:List<Placement>,val stateMarkers:Int=0,val labelPlacements:List<Placement> = emptyList())
    private fun glyphName(shape:String)=when(shape) {
        "triangle-vertex-up"->"notehead-sharp";"triangle-vertex-down"->"notehead-flat"
        "square-vertex-up"->"notehead-double-sharp";"square-edge-up"->"notehead-double-flat"
        "conventional"->null;else->error("Unknown canonical notehead $shape")
    }
    fun render(canvas:Canvas,width:Float,height:Float,songUs:Long,grades:Map<String,String> = emptyMap()):Receipt {
        require(width>=320 && height>=160 && upper>lower)
        val top=30f;val bottom=height-34f
        val clef=glyphs.getValue("crescent-clef")
        val clefWidthCents=clef.path.computeTightBounds().width*clef.cents/clef.units
        val centsPx=minOf(((bottom-top)/(upper-lower)).toFloat(),(width*0.42f-125f).coerceAtLeast(20f)/clefWidthCents)
        val clefTip=18f+clefWidthCents*centsPx
        val dotX=clefTip+32f
        val dots=scene.getJSONArray("dots").objects()
        val widestDotName=dots.maxOfOrNull { row -> font.measureTextWidth(row.getJSONArray("members").objects().joinToString("/"){it.getString("label")}) } ?: 0f
        val labelInset=metrics.getDouble("dot_height_cents").toFloat()*centsPx*0.68f+8f
        val guideLeft=dotX+maxOf(65f,labelInset+widestDotName+10f);val guideRight=minOf(guideLeft+width*0.24f,width*0.68f)
        val nowX=guideRight+22f
        val guideMin=guide.minOf{it.getJSONArray("button_vertices").objects().minOf{p->p.getDouble("x")}}
        val guideMax=guide.maxOf{it.getJSONArray("button_vertices").objects().maxOf{p->p.getDouble("x")}}
        fun guideX(value:Double)=(guideLeft+(value-guideMin)/(guideMax-guideMin)*(guideRight-guideLeft)).toFloat()
        val pixelsPerUs=(width-nowX-30f)/5_000_000f
        fun y(cents:Double)=(bottom-(cents-lower)*centsPx).toFloat()
        fun x(time:Long)=nowX+(time-songUs)*pixelsPerUs
        fun paint(color:Int,stroke:Float=0f)=Paint().apply {this.color=color;isAntiAlias=true;if(stroke>0){mode=PaintMode.STROKE;strokeWidth=stroke}}
        val paper=0xFFF1EBDD.toInt();val ink=0xFF25383D.toInt();val green=0xFF477957.toInt()
        // clear() affects the shared Compose render target, including siblings.
        // Paint only this canvas's local rectangle through its current transform.
        paint(paper).use {canvas.drawRect(Rect.makeWH(width,height),it)}
        fun line(x1:Float,y1:Float,x2:Float,y2:Float,color:Int,stroke:Float) {paint(color,stroke).use{canvas.drawLine(x1,y1,x2,y2,it)}}
        fun text(value:String,x:Float,y:Float,color:Int=ink) {paint(color).use{canvas.drawString(value,x,y,font,it)}}
        val first=floor((lower-origin)/period).toInt()-1;val last=ceil((upper-origin)/period).toInt()+1
        val staffLines=model.getJSONArray("ji_lines").objects().filter{it.getBoolean("visible")}
        val clip=Rect.makeLTRB(12f,top,width-12f,bottom)
        var clefs=0;var topCaps=0;var bottomCaps=0;var closedContours=true
        fun transformed(glyph:Glyph,atX:Float,atY:Float):Path {
            val scale=glyph.cents*centsPx/glyph.units
            return Path().addPath(glyph.path).transform(Matrix33.makeTranslate(atX-glyph.x*scale,atY-glyph.y*scale).makeConcat(Matrix33.makeScale(scale)))
        }
        fun head(shape:String,atX:Float,atY:Float,color:Int,hollow:Boolean=false) {
            val glyph=glyphName(shape)?.let(glyphs::getValue)
            if(glyph==null) {
                val h=metrics.getDouble("dot_height_cents").toFloat()*centsPx
                paint(color,if(hollow)maxOf(1f,h*0.13f) else 0f).use{canvas.drawOval(Rect.makeXYWH(atX-h*0.68f,atY-h/2,h*1.36f,h),it)}
            } else transformed(glyph,atX,atY).use {path->paint(color).use{canvas.drawPath(path,it)}}
        }
        // Pure-ratio scaffold remains stationary while the tuned notes and
        // guide move. Visibility of higher-limit lines comes from the Kernel.
        // The ratio table contains only interior lines; Do repeats at each
        // period boundary independently of those visibility settings.
        for(k in first..last) {
            val cents=origin+k*period
            if(cents<lower-1e-6 || cents>upper+1e-6)continue
            line(clefTip-70f,y(cents),width-15f,y(cents),0xFF647375.toInt(),metrics.getDouble("do_pen_cents").toFloat()*centsPx)
        }
        for(k in first..last)for(staffLine in staffLines) {
            val cents=origin+k*period+staffLine.getDouble("cents")
            if(cents<lower-1e-6 || cents>upper+1e-6)continue
            val limit=staffLine.getInt("limit")
            val color=when {limit<=3->0xFF9AA8A0.toInt();limit<=5->0xFFCDD0C3.toInt();else->0xFF91B4CA.toInt()}
            line(clefTip-70f,y(cents),width-15f,y(cents),color,if(limit<=3)1.4f else 0.7f)
        }
        val visibleEnd=songUs+ceil(((width-nowX)/pixelsPerUs).toDouble()).toLong()
        for(beat in beats.overlapping(songUs,visibleEnd)) {
            val at=x(beat.getLong("at_us"));if(at<nowX || at>width)continue
            line(at,top,at,bottom,if(beat.getBoolean("measure"))0xFFBAC3B7.toInt() else 0xFFDFDED0.toInt(),1f)
        }
        for(k in first..last) {
            val start=origin+k*period;val end=start+period
            if(end<=lower || start>=upper)continue
            val glyph=glyphs.getValue("crescent-clef")
            transformed(glyph,clefTip,y(end)).use {path->
                Path().addRect(clip).use {rectangle->
                    checkNotNull(Path.makeCombining(path,rectangle,PathOp.INTERSECT)).use {closed->
                        closedContours=closedContours && closed.isLastContourClosed
                        paint(paper).use{canvas.drawPath(closed,it)}
                        paint(ink,glyph.stroke*glyph.cents*centsPx/glyph.units).use{canvas.drawPath(closed,it)}
                    }
                }
            }
            clefs++;if(end>upper)topCaps++;if(start<lower)bottomCaps++
        }
        for(stack in dots) {
            val cents=stack.getDouble("cents")
            if(cents<lower-1e-6 || cents>upper+1e-6)continue
            val members=stack.getJSONArray("members").objects()
            members.asReversed().forEachIndexed {index,member->
                val atX=dotX+index*7f;val shape=member.getString("shape")
                head(shape,atX,y(cents),ink,true)
                if(member.getInt("nGen")==scene.getInt("tonic_n_gen")) {
                    val shift=when(shape){"triangle-vertex-up"->metrics.getDouble("sharp_ring_shift_cents");"triangle-vertex-down"->metrics.getDouble("flat_ring_shift_cents");else->0.0}
                    val ring=glyphs.getValue("tonic-indicator")
                    transformed(ring,atX,y(cents+shift)).use {path->paint(green,ring.stroke*ring.cents*centsPx/ring.units).use{canvas.drawPath(path,it)}}
                }
            }
            text(members.joinToString("/"){it.getString("label")},dotX+metrics.getDouble("dot_height_cents").toFloat()*centsPx*0.68f+8f,y(cents)+4f)
        }
        val placements=mutableListOf<Placement>()
        val guidePlacements=mutableListOf<Placement>()
        val activeNotes=cueIntervals.overlapping(songUs,songUs).map{it.getInt("n_per") to it.getInt("n_gen")}.toHashSet()
        canvas.save();canvas.clipRect(Rect.makeLTRB(guideLeft-3,top-15,nowX,bottom+15))
        for(cell in guide) {
            val center=cell.getJSONObject("center");val atX=guideX(center.getDouble("x"));val atY=y(center.getDouble("y"))
            val active=(cell.getInt("n_per") to cell.getInt("n_gen")) in activeNotes
            val color=if(active)0xFF347D82.toInt() else 0xFF9BADA2.toInt()
            line(atX,atY,nowX,atY,color,if(active)1.5f else 0.6f)
            Path().use {path->cell.getJSONArray("button_vertices").objects().forEachIndexed {index,point->val px=guideX(point.getDouble("x"));val py=y(point.getDouble("y"));if(index==0)path.moveTo(px,py)else path.lineTo(px,py)};path.closePath()
                Path().addRect(Rect.makeLTRB(guideLeft-3,top-15,nowX,bottom+15)).use {rectangle->checkNotNull(Path.makeCombining(path,rectangle,PathOp.INTERSECT)).use {closed->
                    check(closed.isLastContourClosed)
                    paint(if(active)0xFFB8D4BE.toInt() else paper).use{canvas.drawPath(closed,it)}
                    paint(color,if(active)1.8f else 0.8f).use{canvas.drawPath(closed,it)}
                }}
            }
            text(cell.getString("label"),atX-10f,atY+4f,ink)
            guidePlacements.add(Placement("${cell.getInt("n_per")}:${cell.getInt("n_gen")}",atX,atY))
        }
        canvas.restore()
        canvas.save();canvas.clipRect(Rect.makeLTRB(nowX-15,top-15,width-12,bottom+15))
        val labelRows=mutableMapOf<Pair<Long,Int>,Int>()
        val labelPlacements=mutableListOf<Placement>()
        val visibleStart=songUs-ceil((15f/pixelsPerUs).toDouble()).toLong()
        for(note in noteIntervals.overlapping(visibleStart,visibleEnd)) {
            val at=x(note.getLong("onset_us"));val end=x(note.getLong("onset_us")+note.getLong("duration_us"))
            if(end<nowX-15 || at>width-12)continue
            val pitch=y(note.getDouble("cents"));val id=note.getString("id");val target=note.getBoolean("target")
            val color=when(grades[id]) {"miss"->0xFFBA695D.toInt();"held","done"->0xFF709C61.toInt();else->if(target)0xFF347D82.toInt() else 0xFFBDC7B8.toInt()}
            val h=metrics.getDouble("dot_height_cents").toFloat()*centsPx
            durationBarPath(note.getString("shape"),maxOf(at,nowX-15),minOf(maxOf(end,at+2f),width-12),pitch,h).use {path->paint(color).use{canvas.drawPath(path,it)}}
            if(target){
                val key=(maxOf(at+4f,nowX+4)*2).toLong() to (pitch*2).toInt();val row=labelRows.getOrDefault(key,0);labelRows[key]=row+1
                val labelX=maxOf(at+4f,nowX+4)
                val above=pitch-h/2-5f-row*15f
                val labelY=if(above<14f)pitch+h/2+15f+row*15f else above
                text(note.getString("label"),labelX,labelY,color);labelPlacements.add(Placement(id,labelX,labelY))
            }
            placements.add(Placement(id,at,pitch))
        }
        var stateMarkers=0
        for(cue in stateCues.overlapping(songUs,visibleEnd)) {
            val atUs=cue.getLong("at_us");val at=x(atUs)
            if(atUs<=songUs || at>width-12)continue
            line(at,top,at,bottom,0xFFB18A3B.toInt(),1.6f)
            if(stateMarkers==0)text(if(cue.getBoolean("require_gesture"))"SHIFT" else "STATE",maxOf(nowX+4,at-45),top+14,0xFF795C22.toInt())
            stateMarkers++
        }
        canvas.restore()
        line(nowX,top-12,nowX,bottom+12,green,3f)
        text("NOW",nowX-14,bottom+28,green)
        return Receipt(clefs,topCaps,bottomCaps,placements,clefTip,(first..last).map{origin+it*period}.filter{it>lower && it<upper}.map(::y),closedContours,guidePlacements,stateMarkers,labelPlacements)
    }
    override fun close(){glyphs.values.forEach{it.path.close()};font.close();typeface.close()}
}

/** Note onset/release are the bar edges. Teeth stay inside the natural bar's
 * height, with depth one third, as required by JammerShujaa_NLSpec's edge rules. */
internal fun durationBarPath(shape:String,left:Float,right:Float,center:Float,height:Float):Path {
    val top=center-height/2;val bottom=center+height/2
    val sharp=shape in listOf("triangle-vertex-up","square-vertex-up")
    val flat=shape in listOf("triangle-vertex-down","square-edge-up")
    require(shape=="conventional" || sharp || flat)
    require(left.isFinite() && right.isFinite() && center.isFinite() && height.isFinite() && right>=left && height>0)
    val count=ceil((right-left)/maxOf(1f,height*0.8f)).toInt().coerceIn(1,4096)
    val path=Path().moveTo(left,top)
    if(sharp)for(i in 0 until count){path.lineTo(left+(right-left)*(i+0.5f)/count,top+height/3);path.lineTo(left+(right-left)*(i+1)/count,top)}else path.lineTo(right,top)
    path.lineTo(right,bottom)
    if(flat)for(i in count downTo 1){path.lineTo(left+(right-left)*(i-0.5f)/count,bottom-height/3);path.lineTo(left+(right-left)*(i-1)/count,bottom)}else path.lineTo(left,bottom)
    return path.closePath()
}
